"""Record and consume a historical cancellation proved by a protected recorder."""

from __future__ import annotations

import base64
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Literal

from election_guide.hosting.promotion import (
    download_actions_artifact,
    verify_merged_release_relation,
)
from election_guide.release import cancellation_handoff as handoff
from election_guide.release import cancelled_upload as incident
from election_guide.release import workflow
from election_guide.release.automation_models import (
    ArtifactRef,
    OperationalRecord,
    OperationReceipt,
    PositiveId,
    Producer,
    PublicationResult,
    Sha256,
)
from election_guide.release.evidence import (
    current_producer,
    read_issue_evidence,
    read_pending_preupload_evidence,
    read_preupload_evidence,
    retain_v1_evidence,
    unsealed_source_parts,
    validate_deployment,
    workflow_owned,
)
from election_guide.release.preupload import sha
from election_guide.serialization import canonical_json_bytes

REPOSITORY = incident.REPOSITORY
REQUEST = Path("config/hosting/preupload-cancellation.json")
REPORT = "terminal-preupload-cancellation.json"
AUTHENTICATE_STEP = "Authenticate historical cancellation disposition"
ERROR = "proved terminal pre-upload cancellation; original intent retained"
# The complete protected recorder/verifier generation, including transitive code.
RECORDER_TREE = "47d9c4449bf134ed73875caa354ae4b2e26c0f65"


class CancellationRequest(OperationalRecord):
    kind: Literal["protected-skipped-sole-uploader-v1"]
    original: Producer
    github_deployment_id: PositiveId
    witness_producer: Producer
    witness_sha256: Sha256
    verified_receipt_sha256: Sha256
    verified_deployment_id: PositiveId
    verified_status_pair_sha256: Sha256


class CancellationDisposition(OperationalRecord):
    issuer: Producer
    request: CancellationRequest


def reviewed_request() -> CancellationRequest:
    request = CancellationRequest.model_validate_json(REQUEST.read_bytes())
    if (
        request.original != incident.ORIGINAL
        or request.github_deployment_id != incident.DEPLOYMENT_ID
    ):
        raise ValueError("unsupported original cancellation producer or intent")
    return request


def authenticated_history(
    request: CancellationRequest,
) -> tuple[PublicationResult, dict[str, Any], OperationReceipt]:
    """Require independent, complete issue custody of the recorder and accepted upload."""
    issuer = request.witness_producer
    if (
        issuer.repository != request.original.repository
        or issuer.workflow_sha != issuer.source_sha
        or issuer.run_attempt != 1
        or workflow.git(Path.cwd(), "rev-parse", f"{issuer.source_sha}^{{tree}}") != RECORDER_TREE
        or workflow.git(Path.cwd(), "show", "-s", "--format=%P", issuer.source_sha)
        != request.original.source_sha
    ):
        raise ValueError("unsupported protected cancellation recorder")
    custody = read_issue_evidence(issuer.repository, incident.ISSUE_NUMBER)
    if unsealed_source_parts(custody.comments, issuer.source_sha):
        raise ValueError("incomplete evidence on the accepted successor")
    (old,) = (
        r
        for r, files in custody.completed
        if r.producer == request.original
        and r.phase == "publication"
        and r.state == "published"
        and not files
        and r.publication.published.candidate.producer == request.original
        and sha(canonical_json_bytes(r.publication.model_dump(mode="json")))
        == incident.PUBLICATION_SHA256
    )
    if any(
        r.producer.source_sha == request.original.source_sha and r != old and r.error != ERROR
        for r, _ in custody.completed
    ):
        raise ValueError("additional evidence on original cancellation source")
    successor = [
        (r, files) for r, files in custody.completed if r.producer.source_sha == issuer.source_sha
    ]
    if len(successor) != 3 or any(r.producer != issuer for r, _ in successor):
        raise ValueError("missing, additional or conflicting successor evidence")
    ((published, files),) = (
        (r, f) for r, f in successor if r.phase == "publication" and r.state == "published"
    )
    (final,) = (r for r, _ in successor if r.state == "verified")
    (uploaded,) = (r for r, _ in successor if r.phase == "deployment" and r.state == "published")
    if (
        set(files) != {"cancellation-693.json"}
        or sha(files["cancellation-693.json"]) != request.witness_sha256
        or sha(canonical_json_bytes(final.model_dump(mode="json")))
        != request.verified_receipt_sha256
        or final.publication != published.publication
        or uploaded.publication != published.publication
        or final.publication.published.candidate.producer != issuer
        or final.upload is None
        or uploaded.upload != final.upload
        or final.upload.producer != issuer
        or final.upload.github_deployment_id != request.verified_deployment_id
    ):
        raise ValueError("protected cancellation witness or verified successor receipt differs")
    report = json.loads(files["cancellation-693.json"])
    incident.require_fields(report, kind="original-job-skipped-uploader")
    incident.require_fields(
        report["source_witness"], publication=old.publication.model_dump(mode="json")
    )
    incident.require_fields(
        report["manifest"], producer=issuer.model_dump(mode="json"), tree=RECORDER_TREE
    )
    return old.publication, report, final


def authenticate_checkpoint(request: CancellationRequest, report: dict[str, Any]) -> None:
    """First recording requires the actual protected archive and its timely readback."""
    ref = ArtifactRef.model_validate(report["checkpoint"])
    producer = request.witness_producer
    if (
        ref.producer != producer
        or ref.name != f"cancellation-693-{producer.run_id}-1"
        or ref.digest.size > 12_000_000
    ):
        raise ValueError("invalid protected checkpoint reference")
    handoff.verify_recorder(producer)
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        download_actions_artifact(ref, directory)
        if {p.name for p in directory.iterdir()} != {*handoff.FILES, "manifest.json"}:
            raise ValueError("incomplete protected checkpoint")
        manifest = report["manifest"]
        if (
            (directory / "manifest.json").read_bytes() != canonical_json_bytes(manifest)
            or manifest["files"]
            != {name: sha((directory / name).read_bytes()) for name in handoff.FILES}
            or (directory / "request.json").read_bytes() != canonical_json_bytes(report["request"])
            or (directory / "github.json").read_bytes()
            != canonical_json_bytes(report["source_witness"])
            or (directory / "upload.zip").read_bytes()
            != base64.b64decode(report["upload_wrapper"], validate=True)
        ):
            raise ValueError("durable cancellation report differs from the protected checkpoint")


def authorizing_commit() -> str:
    # The newly reviewed request is append-only. Its introducing protected
    # merge identifies the exact verifier generation even after CI evolves.
    commits = workflow.git(
        Path.cwd(), "log", "--first-parent", "--format=%H", "HEAD", "--", str(REQUEST)
    ).splitlines()
    if len(commits) != 1:
        raise ValueError("missing or modified protected cancellation request")
    return commits[0]


def check_issuer(proof: CancellationDisposition) -> None:
    issuer = proof.issuer
    if (
        issuer.repository != proof.request.original.repository
        or issuer.source_sha != proof.request.original.source_sha
        or issuer.workflow_sha != authorizing_commit()
        or issuer.workflow_sha in {issuer.source_sha, proof.request.witness_producer.workflow_sha}
        or CancellationRequest.model_validate_json(
            workflow.git(Path.cwd(), "show", f"{issuer.workflow_sha}:{REQUEST}")
        )
        != proof.request
    ):
        raise ValueError("disposition requires its own reviewed main request")
    run = workflow.read_object(
        f"repos/{issuer.repository}/actions/runs/{issuer.run_id}/attempts/{issuer.run_attempt}"
    )
    incident.require_fields(
        run,
        id=issuer.run_id,
        run_attempt=issuer.run_attempt,
        head_sha=issuer.workflow_sha,
        head_branch="main",
        event="push",
        path=incident.WORKFLOW,
        workflow_id=incident.WORKFLOW_ID,
    )
    for key in ("repository", "head_repository"):
        incident.require_fields(run[key], full_name=issuer.repository, id=incident.REPOSITORY_ID)

    jobs = workflow.read_rows(
        f"repos/{issuer.repository}/actions/runs/{issuer.run_id}/attempts/{issuer.run_attempt}/jobs?per_page=100",
        "jobs",
    )
    matches = [j for j in jobs if j.get("name") == "Publication build"]
    if len(matches) != 1:
        raise ValueError("disposition issuer requires its own completed Publication build")
    job = matches[0]
    incident.require_fields(
        job,
        run_id=issuer.run_id,
        run_attempt=issuer.run_attempt,
        head_sha=issuer.workflow_sha,
        status="completed",
        conclusion="success",
    )
    (step,) = (s for s in job["steps"] if s.get("name") == AUTHENTICATE_STEP)
    incident.require_fields(step, status="completed", conclusion="success")


def carrier(proof: CancellationDisposition, original: PublicationResult) -> OperationReceipt:
    return OperationReceipt(
        phase="deployment",
        state="failed",
        producer=proof.issuer,
        publication=original,
        upload=None,
        verification_sha256=None,
        error=ERROR,
    )


def recorded(
    request: CancellationRequest, original: PublicationResult
) -> CancellationDisposition | None:
    records = read_preupload_evidence(original, exact=True)
    original_receipts = [(r, files) for r, files in records if r.producer == request.original]
    if len(original_receipts) != 1 or original_receipts[0][0].publication != original:
        raise ValueError("original cancellation publication is ambiguous")
    others = [(r, files) for r, files in records if r.producer != request.original]
    if not others:
        return None
    ((receipt, files),) = others
    if set(files) != {REPORT}:
        raise ValueError("original source has additional or unrelated evidence")
    proof = CancellationDisposition.model_validate_json(files[REPORT])
    if proof.request != request or receipt != carrier(proof, original):
        raise ValueError("non-upload disposition conflicts with its carrier or request")
    check_issuer(proof)
    return proof


def reconcile(phase: Literal["inspect", "authenticate", "record"]) -> None:
    incident.check_inspector_context()
    expected_job = "publication-evidence" if phase == "record" else "publication"
    if (
        os.environ.get("GITHUB_JOB") != expected_job
        or os.environ.get("GITHUB_EVENT_NAME") != "push"
    ):
        raise ValueError("expected the protected main cancellation proof job")
    request = reviewed_request()
    current = current_producer(request.original.source_sha)
    workflow.capture_source(Path.cwd(), current.workflow_sha)
    original, report, accepted = authenticated_history(request)
    pending = read_pending_preupload_evidence(original, error=ERROR, exact=True)
    existing = None if pending else recorded(request, original)
    if phase == "inspect":
        with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
            output.write(f"capture={'true' if not pending and not existing else 'false'}\n")
        return
    if phase == "authenticate":
        if existing or pending:
            raise ValueError("historical authentication requires an unrecorded disposition")
        if current.workflow_sha != authorizing_commit():
            raise ValueError(
                "first authentication requires the protected request's introducing merge"
            )
        pr = verify_merged_release_relation(Path.cwd(), source_sha=current.workflow_sha)
        details = workflow.read_object(f"repos/{current.repository}/pulls/{pr}")
        incident.require_fields(details, merged=True, merge_commit_sha=current.workflow_sha)
        incident.require_fields(details["merged_by"], id=handoff.OWNER, type="User")
        branch = workflow.read_object(f"repos/{current.repository}/branches/main")
        incident.require_fields(branch, protected=True)
        incident.require_fields(branch["commit"], sha=current.workflow_sha)
        authenticate_checkpoint(request, report)
        incident.require_fields(report["source_witness"], **incident.check_execution())
        check_live_history(request, original, accepted)
        return
    if existing:
        return
    # With zero parts there is no durable issuer to resume. Only a full
    # authentication in this attempt can qualify it to start a new record.
    proof = CancellationDisposition(
        issuer=pending[0].producer if pending else current, request=request
    )
    check_issuer(proof)
    retain_v1_evidence(
        carrier(proof, original),
        issue_number=incident.ISSUE_NUMBER,
        reports={REPORT: canonical_json_bytes(proof.model_dump(mode="json"))},
        require_exact_prefix=True,
    )
    if recorded(request, original) != proof:
        raise ValueError("sealed cancellation disposition could not be recovered independently")


def require_recorded(request: CancellationRequest, publication: PublicationResult) -> None:
    original, _, accepted = authenticated_history(request)
    if publication != original or recorded(request, original) is None:
        raise ValueError("original upload is unverified; missing durable cancellation disposition")
    check_live_history(request, original, accepted)


def check_live_history(
    request: CancellationRequest,
    original: PublicationResult,
    accepted: OperationReceipt,
) -> None:
    incident.check_deployments(original)
    incident.check_execution()
    root = f"repos/{request.original.repository}/deployments"
    accepted_row = workflow.read_object(f"{root}/{request.verified_deployment_id}")
    incident.require_fields(accepted_row, id=request.verified_deployment_id)
    validate_deployment(accepted_row, accepted.publication)
    statuses = workflow.read_rows(f"{root}/{request.verified_deployment_id}/statuses?per_page=100")
    # GitHub lists newest first. Preserve the complete original success and
    # in-progress objects. Only newer workflow-owned inactivation can follow.
    pair = statuses[-2:]
    if len(pair) != 2 or sha(canonical_json_bytes(pair)) != request.verified_status_pair_sha256:
        raise ValueError("accepted successor's original status history changed")
    assert accepted.upload is not None
    if [s.get("state") for s in pair] != ["success", "in_progress"] or any(
        not workflow_owned(s.get("creator"))
        or s.get("environment_url") != accepted.upload.deployment_url
        for s in pair
    ):
        raise ValueError("accepted statuses do not bind the verified upload")
    previous_id = pair[0]["id"]
    for status in reversed(statuses[:-2]):
        identifier = status.get("id")
        if (
            type(identifier) is not int
            or identifier <= previous_id
            or status.get("state") != "inactive"
            or not workflow_owned(status.get("creator"))
        ):
            raise ValueError("unexpected subsequent status on the accepted deployment")
        previous_id = identifier
    incident.require_original_attempt()

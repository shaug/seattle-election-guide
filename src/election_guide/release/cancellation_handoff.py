"""One timely protected checkpoint for the ordinary #797 squash-and-push release."""

from __future__ import annotations

import base64
import json
import os
import re
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from election_guide.github_cli import download_gh
from election_guide.hosting.promotion import download_actions_artifact
from election_guide.release import cancelled_upload as incident
from election_guide.release import workflow
from election_guide.release.automation_models import ArtifactRef, Producer, PublicationResult
from election_guide.release.evidence import current_producer, read_preupload_evidence
from election_guide.release.preupload import sha
from election_guide.release.publication import verify_published_release_source
from election_guide.serialization import canonical_json_bytes

ROOT = f"repos/{incident.REPOSITORY}"
PR = 797
OWNER = 52272
REQUEST_PATH = "config/hosting/cancellation-693.json"
REQUEST_BLOB = "d051bd2dc2c25a86e02c30d3611e16777e0b6a86"
SITE_DIGEST = "aac34e544f9f79190693129237eef9f505f7cbb023cd87ec30bffcbdd7a31638"
SUCCESSOR = "2026-general.146"
FILES = ("upload.zip", "promotion.zip", "canonical.zip", "github.json", "request.json")


def reviewed_request(source: str) -> dict[str, Any]:
    """Read the exact request from the commit accepted by the ordinary release gate."""
    workflow.capture_source(Path.cwd(), source)
    if (
        workflow.git(Path.cwd(), "rev-parse", f"{source}:{REQUEST_PATH}") != REQUEST_BLOB
        or sha(Path("config/hosting/site.yaml").read_bytes()) != SITE_DIGEST
    ):
        raise ValueError("different #693 incident request or successor declaration")
    return json.loads(workflow.git(Path.cwd(), "cat-file", "blob", REQUEST_BLOB))


def checked_baseline(request: dict[str, Any]) -> dict[str, Any]:
    """Consume this job's ordinary live Updates check, bound to its verified staging."""
    report = json.loads(Path("dist/updates-check.json").read_bytes())
    incident.require_fields(
        report,
        result="pass",
        baseline=request["production_baseline"],
        candidate_manifest_sha256=sha(
            Path("dist/cloudflare-site/deployment-manifest.json").read_bytes()
        ),
    )
    return report["baseline"]


def protected_push() -> Producer:
    incident.check_inspector_context()
    source = workflow.git(Path.cwd(), "rev-parse", "HEAD")
    producer = current_producer(source)
    if (
        os.environ.get("GITHUB_EVENT_NAME") != "push"
        or producer.workflow_sha != source
        or producer.repository != incident.REPOSITORY
        or producer.run_attempt != 1
        or workflow.git(Path.cwd(), "show", "-s", "--format=%P", source) != incident.SOURCE
    ):
        raise ValueError("expected only the first #797 squash push to protected main")
    main = workflow.read_object(f"{ROOT}/branches/main")
    incident.require_fields(main, protected=True)
    incident.require_fields(main["commit"], sha=source)
    run = workflow.read_object(f"{ROOT}/actions/runs/{producer.run_id}")
    incident.require_fields(
        run,
        id=producer.run_id,
        run_attempt=1,
        workflow_id=incident.WORKFLOW_ID,
        path=incident.WORKFLOW,
        event="push",
        head_branch="main",
        head_sha=source,
    )
    for key in ("repository", "head_repository"):
        incident.require_fields(run[key], id=incident.REPOSITORY_ID, full_name=incident.REPOSITORY)
    return producer


def reviewed_subject(producer: Producer) -> tuple[str, str, str]:
    pr = workflow.read_object(f"{ROOT}/pulls/{PR}")
    incident.require_fields(pr, number=PR, merged=True, merge_commit_sha=producer.source_sha)
    incident.require_fields(pr["base"], ref="main", sha=incident.SOURCE)
    for key in ("base", "head"):
        incident.require_fields(
            pr[key]["repo"], id=incident.REPOSITORY_ID, full_name=incident.REPOSITORY
        )
    incident.require_fields(pr["user"], id=OWNER)
    incident.require_fields(pr["merged_by"], id=OWNER, type="User")
    head = pr["head"]["sha"]
    tree = workflow.git(Path.cwd(), "rev-parse", f"{producer.source_sha}^{{tree}}")
    # The PR ref need no longer exist after squash. Compare the immutable Git trees.
    if not isinstance(head, str) or not re.fullmatch(r"[0-9a-f]{40}", head):
        raise ValueError("invalid #797 reviewed head")
    commit = workflow.read_object(f"{ROOT}/git/commits/{head}")
    incident.require_fields(commit, sha=head)
    incident.require_fields(commit["tree"], sha=tree)
    if workflow.git(Path.cwd(), "diff", "--name-only", incident.SOURCE, "HEAD", "--", "data"):
        raise ValueError("successor changes the certified data package")
    return head, tree, pr["merged_at"]


def download(endpoint: str, path: Path, *, size: int, digest: str, asset: bool = False) -> None:
    args = ["gh", "api", f"{ROOT}/{endpoint}"]
    if asset:
        args.extend(["-H", "Accept: application/octet-stream"])
    download_gh(args, path, "could not retrieve #693 source witness")
    if path.stat().st_size != size or sha(path.read_bytes()) != digest:
        raise ValueError("downloaded #693 witness differs from authenticated identity")


def capture(directory: Path) -> None:
    if os.environ.get("GITHUB_JOB") != "publication":
        raise ValueError("the protected publication job must capture the checkpoint")
    producer = protected_push()
    head, tree, merged = reviewed_subject(producer)
    request = reviewed_request(producer.source_sha)
    baseline = checked_baseline(request)
    published = incident.original_publication()
    directory.mkdir(parents=True, exist_ok=False)
    for name, ref in (
        ("upload.zip", incident.UPLOAD_ARTIFACT),
        ("promotion.zip", published.promotion_artifact),
    ):
        download(
            f"actions/artifacts/{ref.id}/zip",
            directory / name,
            size=ref.digest.size,
            digest=ref.digest.sha256,
        )
    observed = incident.inspect_cancellation(directory / "upload.zip", directory / "promotion.zip")
    archive = published.published
    verify_published_release_source(ROOT, incident.RELEASE_VERSION, incident.SOURCE)
    release = workflow.read_object(f"{ROOT}/releases/tags/{incident.RELEASE_VERSION}")
    incident.require_fields(release, id=archive.release_id, draft=False, prerelease=False)
    assets = workflow.read_rows(f"{ROOT}/releases/{archive.release_id}/assets?per_page=100")
    if len(assets) != 1:
        raise ValueError("ambiguous original release asset")
    incident.require_fields(
        assets[0],
        id=archive.asset_id,
        name=archive.asset_name,
        digest=f"sha256:{archive.archive.sha256}",
        size=archive.archive.size,
        state="uploaded",
    )
    download(
        f"releases/assets/{archive.asset_id}",
        directory / "canonical.zip",
        size=archive.archive.size,
        digest=archive.archive.sha256,
        asset=True,
    )
    (directory / "github.json").write_bytes(
        canonical_json_bytes({**observed, "asset": assets[0], "public_baseline": baseline})
    )
    (directory / "request.json").write_bytes(canonical_json_bytes(request))
    manifest = {
        "producer": producer.model_dump(mode="json"),
        "head": head,
        "tree": tree,
        "merged_at": merged,
        "files": {name: sha((directory / name).read_bytes()) for name in FILES},
    }
    (directory / "manifest.json").write_bytes(canonical_json_bytes(manifest))


def checkpoint(producer: Producer) -> ArtifactRef:
    name = f"cancellation-693-{producer.run_id}-1"
    ref = workflow.capture_artifact(
        producer=producer,
        artifact_id=int(os.environ.get("SEG_693_CHECKPOINT_ID") or 0),
        digest=os.environ.get("SEG_693_CHECKPOINT_DIGEST", ""),
        name=name,
        retry_visibility=True,
    )
    meta = workflow.read_object(f"{ROOT}/actions/artifacts/{ref.id}")
    incident.require_fields(
        meta,
        id=ref.id,
        name=name,
        expired=False,
        digest=f"sha256:{ref.digest.sha256}",
        size_in_bytes=ref.digest.size,
    )
    if max(
        datetime.fromisoformat(meta[key]) for key in ("created_at", "updated_at")
    ) >= datetime.fromisoformat(incident.PROMOTION_EXPIRY):
        raise ValueError("the protected recorder missed the first source witness deadline")
    if ref.digest.size > 12_000_000:
        raise ValueError("oversized #693 checkpoint")
    return ref


SEAL_STEP = "Authenticate completed checkpoint before publication"


def seal() -> None:
    if os.environ.get("GITHUB_JOB") != "publication":
        raise ValueError("the protected publication job must seal the checkpoint")
    producer = protected_push()
    checkpoint_reports(producer, subject=reviewed_subject(producer))
    if datetime.now(UTC) >= datetime.fromisoformat(incident.PROMOTION_EXPIRY):
        raise ValueError("protected checkpoint readback missed the first source witness deadline")


def verify_recorder(producer: Producer) -> None:
    jobs = workflow.read_rows(
        f"{ROOT}/actions/runs/{producer.run_id}/attempts/1/jobs?per_page=100", "jobs"
    )
    records = [job for job in jobs if job.get("name") == "Publication build"]
    if len(records) != 1:
        raise ValueError("missing or ambiguous protected publication recorder")
    job = records[0]
    incident.require_fields(
        job,
        run_id=producer.run_id,
        run_attempt=1,
        head_sha=producer.source_sha,
        status="completed",
        conclusion="success",
    )
    steps = [step for step in job["steps"] if step.get("name") == SEAL_STEP]
    if len(steps) != 1:
        raise ValueError("missing or ambiguous protected checkpoint readback")
    step = steps[0]
    incident.require_fields(step, status="completed", conclusion="success")
    if datetime.fromisoformat(step["completed_at"]) >= datetime.fromisoformat(
        incident.PROMOTION_EXPIRY
    ):
        raise ValueError("protected readback completed after the first source witness deadline")


def admit_successor(publication: PublicationResult) -> None:
    producer = protected_push()
    candidate = publication.published.candidate
    if (
        candidate.producer != producer
        or candidate.declaration.release_version != SUCCESSOR
        or candidate.site_manifest_sha256 != SITE_DIGEST
        or candidate.recovered_from is not None
    ):
        raise ValueError("different or replayed #693 successor")
    request = candidate.declaration.publication_request
    if (
        not request
        or request.issue_number != incident.ISSUE_NUMBER
        or request.previous_release_sha != incident.SOURCE
    ):
        raise ValueError("different #693 publication request")
    if os.environ.get("GITHUB_JOB") != "deploy":
        raise ValueError("expected serialized production deployment")
    checked_baseline(reviewed_request(producer.source_sha))
    verify_recorder(producer)
    reports = checkpoint_reports(producer)
    records = read_preupload_evidence(publication)
    if len(records) != 1:
        raise ValueError("expected only the successor's sealed publication checkpoint")
    receipt, retained = records[0]
    if (
        receipt.phase != "publication"
        or receipt.state != "published"
        or receipt.producer != producer
        or receipt.publication != publication
        or retained != reports
    ):
        raise ValueError("successor publication lacks the matching sealed #693 checkpoint")
    original = incident.original_publication()
    witness = json.loads(reports["cancellation-693.json"])["source_witness"]
    incident.require_fields(witness, **incident.check_execution())
    fresh = incident.check_deployments(original)
    # Deployment listing order has no authority. The two full objects and status order do.
    if sorted(fresh["rows"], key=lambda row: row["id"]) != sorted(
        witness["rows"], key=lambda row: row["id"]
    ):
        raise ValueError("original deployment rows differ from the protected checkpoint")
    incident.require_fields(
        witness,
        managed_statuses=fresh["managed_statuses"],
        actions_statuses=fresh["actions_statuses"],
    )
    incident.require_original_attempt()


def checkpoint_reports(
    producer: Producer, *, subject: tuple[str, str, str] | None = None
) -> dict[str, bytes]:
    """Read back all immutable members. Retain a compact witness on the successor publication."""
    request = reviewed_request(producer.source_sha)
    tree = workflow.git(Path.cwd(), "rev-parse", f"{producer.source_sha}^{{tree}}")
    # Only the ID and digest output of this run's protected publication job reach deploy.
    ref = checkpoint(producer)
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        download_actions_artifact(ref, directory)
        if {p.name for p in directory.iterdir()} != {*FILES, "manifest.json"}:
            raise ValueError("incomplete protected checkpoint")
        manifest = json.loads((directory / "manifest.json").read_bytes())
        incident.require_fields(
            manifest,
            producer=producer.model_dump(mode="json"),
            tree=tree,
            files={name: sha((directory / name).read_bytes()) for name in FILES},
        )
        if subject is not None:
            head, tree, merged = subject
            incident.require_fields(manifest, head=head, tree=tree, merged_at=merged)
        if (directory / "request.json").read_bytes() != canonical_json_bytes(request):
            raise ValueError("the protected checkpoint contains a different #693 request")
        original = incident.original_publication()
        observed = json.loads((directory / "github.json").read_bytes())
        incident.require_fields(
            observed,
            publication=original.model_dump(mode="json"),
            public_baseline=request["production_baseline"],
        )
        for name, expected in (
            ("upload.zip", incident.UPLOAD_ARTIFACT.digest),
            ("promotion.zip", original.promotion_artifact.digest),
            ("canonical.zip", original.published.archive),
        ):
            if (
                manifest["files"][name] != expected.sha256
                or (directory / name).stat().st_size != expected.size
            ):
                raise ValueError("protected checkpoint disagrees with original publication")
        return {
            "cancellation-693.json": canonical_json_bytes(
                {
                    "kind": "original-job-skipped-uploader",
                    "checkpoint": ref.model_dump(mode="json"),
                    "manifest": manifest,
                    "request": request,
                    "source_witness": observed,
                    "upload_wrapper": base64.b64encode(
                        (directory / "upload.zip").read_bytes()
                    ).decode("ascii"),
                }
            )
        }

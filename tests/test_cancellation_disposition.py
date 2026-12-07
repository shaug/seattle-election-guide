"""Ordinary admission uses a separately issued negative receipt after protected capture."""

from __future__ import annotations

import base64
import json
import random
from copy import deepcopy
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from election_guide.release import cancellation_disposition as journal
from election_guide.release import cancelled_upload as incident
from election_guide.release import workflow
from election_guide.release.automation_models import ArtifactRef, FileDigest, PublicationResult
from election_guide.serialization import canonical_json_bytes as encode
from tests.test_release_evidence import (
    BOT,
    evidence_setup,  # noqa: F401 # pyright: ignore[reportUnusedImport]
    operation,
    promotion_setup,  # noqa: F401 # pyright: ignore[reportUnusedImport]
    setup_publication,  # noqa: F401 # pyright: ignore[reportUnusedImport]
    successful_report,
)


@pytest.mark.parametrize(
    "case",
    [
        "accepted",
        "resume",
        "zero-parts",
        "zero-parts-expired",
        "zero-parts-moved-tip",
        "missing-progress",
        "changed-progress",
        "later-inactive",
        "out-of-order-inactive",
        "unapproved",
        "expired-before-capture",
        "incomplete",
        "changed-row",
        "missing-row",
        "new-status",
        "different-issuer",
        "additional-hold",
        "unverified-successor",
        "no-protected-step",
        "conflicting-accepted-status",
        "original-upload",
        "same-source",
    ],
)
def test_historical_disposition(
    evidence_setup: tuple[Any, ...],  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    case: str,
) -> None:
    evidence, api, _, fixture, upload, root = evidence_setup
    src = fixture.published.candidate.source_sha
    old = PublicationResult.model_validate_json(
        fixture.model_dump_json()
        .replace(src, "b" * 40)
        .replace(fixture.published.candidate.declaration.release_version, "2026-general.1")
    )
    accepted = PublicationResult.model_validate_json(
        fixture.model_dump_json()
        .replace('"run_attempt":2', '"run_attempt":1')
        .replace("-100-2", "-100-1")
    )
    recorder = accepted.published.candidate.producer
    original = old.published.candidate.producer
    corrected = "c" * 40
    issue = 550
    api.deployments[0]["payload"] = evidence.deployment_payload(accepted)
    upload = upload.model_copy(update={"publication": accepted, "producer": recorder})
    api.statuses[50] = [
        {"id": 3, "state": "success", "creator": BOT, "environment_url": upload.deployment_url},
        {"id": 2, "state": "in_progress", "creator": BOT, "environment_url": upload.deployment_url},
    ]
    oldrow = dict(
        api.deployments[0], id=49, sha=original.source_sha, payload=evidence.deployment_payload(old)
    )
    native: dict[str, Any] = {
        "id": 48,
        "sha": original.source_sha,
        "environment": "production",
        "payload": {},
    }
    api.deployments.extend([native, oldrow])
    api.statuses.update({48: [{"state": "error"}], 49: []})
    for name, value in {
        "ORIGINAL": original,
        "SOURCE": original.source_sha,
        "REPOSITORY": original.repository,
        "ISSUE_NUMBER": issue,
        "DEPLOYMENT_ID": 49,
        "ACTIONS_DEPLOYMENT_ID": 48,
        "PUBLICATION_SHA256": journal.sha(encode(old.model_dump(mode="json"))),
        "MANAGED_ROW_SHA256": journal.sha(encode(oldrow)),
        "ACTIONS_ROW_SHA256": journal.sha(encode(native)),
        "ACTIONS_STATUSES_SHA256": journal.sha(encode(api.statuses[48])),
    }.items():
        monkeypatch.setattr(incident, name, value)
    monkeypatch.setattr(journal, "REPOSITORY", original.repository)
    monkeypatch.setattr(incident, "require_original_attempt", Mock())
    monkeypatch.setattr(
        incident, "check_execution", Mock(return_value={"job": {"conclusion": "cancelled"}})
    )
    reference = ArtifactRef(
        id=75,
        name=f"cancellation-693-{recorder.run_id}-1",
        producer=recorder,
        digest=FileDigest(size=128, sha256="1" * 64),
    )
    witness = {"publication": old.model_dump(mode="json"), "job": {"conclusion": "cancelled"}}
    historical = {"kind": "fixture-only"}
    files = {
        "upload.zip": b"fixture wrapper",
        "canonical.zip": b"fixture archive",
        "promotion.zip": b"fixture promotion",
        "request.json": encode(historical),
        "github.json": encode(witness),
    }
    manifest = {
        "producer": recorder.model_dump(mode="json"),
        "tree": journal.RECORDER_TREE,
        "files": {k: journal.sha(v) for k, v in files.items()},
    }
    files["manifest.json"] = encode(manifest)
    report = encode(
        {
            "kind": "original-job-skipped-uploader",
            "checkpoint": reference.model_dump(mode="json"),
            "manifest": manifest,
            "source_witness": witness,
            "request": historical,
            "upload_wrapper": base64.b64encode(files["upload.zip"]).decode(),
        }
    )

    checkpoint_available = case != "expired-before-capture"

    def download(ref: ArtifactRef, directory: Path) -> None:
        assert ref == reference
        if not checkpoint_available:
            raise ValueError("expired protected checkpoint")
        for name, content in files.items():
            (directory / name).write_bytes(content)

    monkeypatch.setattr(journal, "download_actions_artifact", download)
    monkeypatch.setattr(journal.handoff, "verify_recorder", Mock())
    wait = encode(successful_report(evidence_setup).model_dump(mode="json"))
    final = operation(
        accepted,
        phase="deployment",
        state="verified",
        upload=upload,
        verification_sha256=journal.sha(wait),
    )
    for receipt, reports in [
        (operation(old), {}),
        (operation(accepted), {"cancellation-693.json": report}),
        (operation(accepted, phase="deployment", upload=upload), {}),
    ]:
        evidence.retain_evidence(receipt, issue_number=issue, reports=reports)
    if case != "unverified-successor":
        evidence.retain_evidence(final, issue_number=issue, reports={"production-wait.json": wait})
    request = journal.CancellationRequest(
        kind="protected-skipped-sole-uploader-v1",
        original=original,
        github_deployment_id=49,
        witness_producer=recorder,
        witness_sha256=journal.sha(report),
        verified_receipt_sha256=journal.sha(encode(final.model_dump(mode="json"))),
        verified_deployment_id=50,
        verified_status_pair_sha256=journal.sha(encode(api.statuses[50])),
    )
    journal.REQUEST.parent.mkdir(exist_ok=True, parents=True)
    journal.REQUEST.write_bytes(encode(request.model_dump(mode="json")))
    for name, value in {
        "GITHUB_ACTIONS": "true",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_EVENT_NAME": "push",
        "GITHUB_JOB": "publication",
        "GH_TOKEN": "fixture",
        "GITHUB_WORKFLOW_REF": f"{original.repository}/{incident.WORKFLOW}@refs/heads/main",
        "GITHUB_REPOSITORY": original.repository,
        "GITHUB_RUN_ID": "700",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_SHA": corrected,
        "GITHUB_OUTPUT": str(root / "output"),
    }.items():
        monkeypatch.setenv(name, value)

    def git(_: Path, *args: str) -> str:
        if args == ("rev-parse", "HEAD") or args[0] == "log":
            return corrected
        if args == ("rev-parse", f"{src}^{{tree}}"):
            return journal.RECORDER_TREE
        if args == ("show", "-s", "--format=%P", src):
            return original.source_sha
        if args == ("show", f"{corrected}:{journal.REQUEST}"):
            return journal.REQUEST.read_text()
        raise AssertionError(args)

    monkeypatch.setattr(workflow, "git", git)
    monkeypatch.setattr(journal, "verify_merged_release_relation", Mock(return_value=8))
    step = {"name": journal.AUTHENTICATE_STEP, "status": "completed", "conclusion": "skipped"}

    attempt = 1
    tip = corrected
    publication_job_available = True

    def get(command: list[str], failure: str) -> str:
        endpoint = command[2]
        if endpoint.endswith("/pulls/8"):
            return json.dumps(
                {
                    "merged": True,
                    "merge_commit_sha": corrected,
                    "merged_by": {
                        "id": 0 if case == "unapproved" else journal.handoff.OWNER,
                        "type": "User",
                    },
                }
            )
        if endpoint.endswith("/branches/main"):
            return json.dumps({"protected": True, "commit": {"sha": tip}})
        if f"/actions/runs/700/attempts/{attempt}" in endpoint:
            repo = {"full_name": original.repository, "id": incident.REPOSITORY_ID}
            if "/jobs?" in endpoint:
                if not publication_job_available:
                    return json.dumps([{"jobs": []}])
                return json.dumps(
                    [
                        {
                            "jobs": [
                                {
                                    "name": "Publication build",
                                    "run_id": 700,
                                    "run_attempt": attempt,
                                    "head_sha": corrected,
                                    "status": "completed",
                                    "conclusion": "success",
                                    "steps": [step],
                                }
                            ]
                        }
                    ]
                )
            return json.dumps(
                {
                    "id": 700,
                    "run_attempt": attempt,
                    "repository": repo,
                    "head_repository": repo,
                    "head_sha": corrected,
                    "head_branch": "main",
                    "event": "push",
                    "workflow_id": incident.WORKFLOW_ID,
                    "path": incident.WORKFLOW,
                }
            )
        return api.run(command, failure)

    monkeypatch.setattr(workflow, "run_gh", get)
    before = deepcopy(api.comments)
    if case in {"expired-before-capture", "unapproved", "unverified-successor"}:
        with pytest.raises(ValueError):
            journal.reconcile("authenticate")
        assert api.comments == before
        return
    journal.reconcile("inspect")
    assert (root / "output").read_text() == "capture=true\n"
    journal.reconcile("authenticate")
    assert api.comments == before
    with pytest.raises(ValueError, match="unverified"):
        workflow.require_no_unverified_uploads(original.repository)
    if case != "no-protected-step":
        step["conclusion"] = "success"
    monkeypatch.setenv("GITHUB_JOB", "publication-evidence")
    if case == "no-protected-step":
        with pytest.raises(ValueError):
            journal.reconcile("record")
        assert api.comments == before
        return
    if case.startswith("zero-parts"):
        api.fail_after = len(api.posted)
        with pytest.raises(ValueError):
            journal.reconcile("record")
        assert api.comments == before
        api.fail_after = None

        # A failed-jobs-only attempt has neither a part nor its own authenticator.
        attempt = 2
        monkeypatch.setenv("GITHUB_RUN_ATTEMPT", str(attempt))
        publication_job_available = False
        with pytest.raises(ValueError, match="own completed Publication build"):
            journal.reconcile("record")
        assert api.comments == before

        # Only a fresh, full attempt at the original protected tip can bootstrap.
        attempt = 3
        monkeypatch.setenv("GITHUB_RUN_ATTEMPT", str(attempt))
        monkeypatch.setenv("GITHUB_JOB", "publication")
        publication_job_available = True
        step["conclusion"] = "skipped"
        journal.reconcile("inspect")
        assert (root / "output").read_text().endswith("capture=true\n")
        checkpoint_available = case != "zero-parts-expired"
        tip = "e" * 40 if case == "zero-parts-moved-tip" else corrected
        if case != "zero-parts":
            with pytest.raises(ValueError):
                journal.reconcile("authenticate")
            assert api.comments == before
            return
        journal.reconcile("authenticate")
        step["conclusion"] = "success"
        monkeypatch.setenv("GITHUB_JOB", "publication-evidence")
    if case in {"resume", "incomplete"}:
        api.fail_after = len(api.posted) + 1
        with pytest.raises(ValueError):
            journal.reconcile("record")
        with pytest.raises(ValueError):
            workflow.require_no_unverified_uploads(original.repository)
        if case == "incomplete":
            return
        api.fail_after = None
        monkeypatch.setenv("GITHUB_RUN_ID", "701")
    monkeypatch.setattr(
        journal,
        "download_actions_artifact",
        Mock(side_effect=AssertionError("expired artifact accessed")),
    )
    journal.reconcile("record")
    sealed = deepcopy(api.comments)
    journal.reconcile("record")
    assert api.comments == sealed and api.comments[: len(before)] == before
    proof = journal.recorded(request, old)
    assert proof is not None and proof.issuer.run_id == 700 and proof.issuer.run_attempt == attempt
    if case == "changed-row":
        oldrow["payload"] = {}
    elif case == "missing-row":
        api.deployments.remove(oldrow)
    elif case == "new-status":
        api.statuses[49].append({"state": "in_progress"})
    elif case == "missing-progress":
        api.statuses[50].pop()
    elif case == "changed-progress":
        api.statuses[50][-1]["description"] = "changed"
    elif case in {"later-inactive", "out-of-order-inactive"}:
        api.statuses[50].insert(
            0, {"id": 4 if case == "later-inactive" else 1, "state": "inactive", "creator": BOT}
        )
    elif case == "different-issuer":
        monkeypatch.setattr(journal, "authorizing_commit", Mock(return_value="d" * 40))
    elif case == "additional-hold":
        api.deployments.append(dict(api.deployments[0], id=51))
    elif case == "conflicting-accepted-status":
        api.statuses[50].insert(0, {"state": "error", "creator": BOT})
    elif case == "original-upload":
        earlier = upload.model_copy(
            update={
                "publication": old,
                "source_sha": original.source_sha,
                "producer": original,
                "github_deployment_id": 49,
            }
        )
        evidence.retain_evidence(
            operation(old, phase="deployment", upload=earlier), issue_number=issue, reports={}
        )
    elif case == "same-source":
        with pytest.raises(ValueError, match="existing deployment"):
            workflow.create_deployment(old)
        return
    if case in {"accepted", "resume", "zero-parts", "later-inactive"}:
        workflow.require_no_unverified_uploads(original.repository)
        assert api.comments == sealed
        fresh = PublicationResult.model_validate_json(
            accepted.model_dump_json()
            .replace(src, corrected)
            .replace(accepted.published.candidate.declaration.release_version, "2026-general.300")
        )
        evidence.retain_evidence(operation(fresh), issue_number=issue, reports={})

        def create(endpoint: str, body: dict[str, Any]) -> dict[str, Any]:
            assert endpoint.endswith("/deployments")
            assert body["ref"] == corrected and body["payload"] == evidence.deployment_payload(
                fresh
            )
            return {
                "id": 52,
                "creator": BOT,
                "environment": "production",
                "sha": corrected,
                "payload": body["payload"],
            }

        monkeypatch.setattr(workflow, "post_object", create)
        assert workflow.create_deployment(fresh) == 52
    else:
        with pytest.raises(ValueError):
            workflow.require_no_unverified_uploads(original.repository)


@pytest.mark.parametrize("multipart", [False, True])
def test_exact_sealed_custody(
    evidence_setup: tuple[Any, ...],  # noqa: F811
    multipart: bool,
) -> None:
    from election_guide.release.evidence import Comments, PartMarker, unsealed_source_parts

    evidence, _, _, publication, _, _ = evidence_setup
    receipt = operation(publication)
    source = receipt.producer.source_sha
    notes = random.Random(800).randbytes(60000).hex() if multipart else "fixture"
    reports = {"notes.json": encode({"notes": notes})}
    evidence.retain_evidence(receipt, issue_number=550, reports=reports)
    evidence.retain_v1_evidence(receipt, issue_number=550, reports=reports)
    comments: Comments = evidence.read_issue_evidence(receipt.producer.repository, 550).comments
    assert not unsealed_source_parts(comments, source)  # Both complete representations coexist.
    compressed_kind = "v2-seal" if multipart else "v2-envelope"
    assert any(m.kind == compressed_kind for m, _ in comments.values())
    for kind in ("report", "index"):
        marker, content = next(
            (m, b) for m, b in comments.values() if isinstance(m, PartMarker) and m.kind == kind
        )
        extra = marker.model_copy(update={"report": "unreferenced.json"})
        inventory: Comments = {**comments, max(comments) + 1: (extra, content)}
        with pytest.raises(ValueError, match="unreferenced parts"):
            unsealed_source_parts(inventory, source)
        assert not unsealed_source_parts(inventory, "e" * 40)


def test_recording_requires_exact_pending_prefix(evidence_setup: tuple[Any, ...]) -> None:  # noqa: F811
    evidence, api, _, publication, _, _ = evidence_setup
    receipt = operation(publication)
    reports = {"notes.json": encode({"notes": "fixture"})}
    api.fail_after = 2
    with pytest.raises(ValueError):
        evidence.retain_v1_evidence(receipt, issue_number=550, reports=reports)
    # Losing the first part leaves a gap. Recording must hold before any append.
    api.comments.pop(0)
    before = deepcopy(api.comments)
    api.fail_after = None
    with pytest.raises(ValueError, match="exact recording prefix"):
        evidence.retain_v1_evidence(
            receipt, issue_number=550, reports=reports, require_exact_prefix=True
        )
    assert api.comments == before

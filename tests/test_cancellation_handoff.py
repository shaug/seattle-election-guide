"""One-shot #693 decisions, trusted transport and serialized contradiction checks."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
import yaml

from election_guide.release import cancellation_handoff as handoff
from election_guide.release import cancelled_upload as incident
from election_guide.release import workflow
from election_guide.release.automation_models import (
    ArtifactRef,
    FileDigest,
    OperationReceipt,
    PublicationResult,
)
from election_guide.serialization import canonical_json_bytes
from tests.test_release_evidence import (
    evidence_setup,  # noqa: F401 # pyright: ignore[reportUnusedImport]
    promotion_setup,  # noqa: F401 # pyright: ignore[reportUnusedImport]
    setup_publication,  # noqa: F401 # pyright: ignore[reportUnusedImport]
)

HEAD = "a" * 40
TREE = "b" * 40
DATE = "2026-12-07T00:00:00Z"


@pytest.mark.parametrize(
    "damage", ["valid", "other-commit", "edited-marker", "missing", "other-site"]
)
def test_request_at_exact_source(
    damage: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    marker = Path(handoff.REQUEST_PATH)
    site = Path("config/hosting/site.yaml")
    (tmp_path / marker.parent).mkdir(parents=True)
    (tmp_path / marker).write_bytes(marker.read_bytes())
    # Future declarations can change without rewriting this historical fixture.
    site_digest = handoff.SITE_DIGEST
    (tmp_path / site).write_bytes(b"synthetic .146 declaration")
    monkeypatch.setattr(handoff, "SITE_DIGEST", incident.sha((tmp_path / site).read_bytes()))
    monkeypatch.chdir(tmp_path)
    if damage == "edited-marker":
        marker.write_text(marker.read_text().replace("2026-general.146", "2026-general.147"))
    elif damage == "missing":
        marker.unlink()
    elif damage == "other-site":
        site.write_text("release: different")
    subprocess.run(["git", "init", "-q"], check=True)
    subprocess.run(["git", "add", "."], check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-qm",
            "request",
        ],
        check=True,
    )
    source = HEAD if damage == "other-commit" else workflow.git(tmp_path, "rev-parse", "HEAD")
    if damage != "valid":
        with pytest.raises(ValueError):
            handoff.reviewed_request(source)
        return
    request = handoff.reviewed_request(source)
    assert request["original"] == {
        "release": incident.RELEASE_VERSION,
        "source": incident.SOURCE,
        "workflow_run": incident.ORIGINAL.run_id,
        "attempt": incident.ORIGINAL.run_attempt,
        "job": incident.JOB_ID,
        "managed_deployment": incident.DEPLOYMENT_ID,
        "actions_deployment": incident.ACTIONS_DEPLOYMENT_ID,
        "upload_artifact": incident.UPLOAD_ARTIFACT.id,
        "promotion_artifact": 16000325983,
    }
    assert request["successor"] == {
        "release": handoff.SUCCESSOR,
        "declaration_sha256": site_digest,
    }
    assert request["first_witness_expiry"] == incident.PROMOTION_EXPIRY
    assert (request["repository"], request["issue"], request["pull_request"]) == (
        incident.REPOSITORY,
        incident.ISSUE_NUMBER,
        handoff.PR,
    )


@pytest.mark.parametrize(
    "damage",
    [
        "valid",
        "result",
        "deployment_id",
        "git_commit",
        "repository",
        "production_origin",
        "manifest_sha256",
        "snapshot_sha256",
        "candidate",
        "missing",
    ],
)
def test_public_production_witness(
    damage: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    request = json.loads(Path(handoff.REQUEST_PATH).read_bytes())
    monkeypatch.chdir(tmp_path)
    stage = Path("dist/cloudflare-site/deployment-manifest.json")
    stage.parent.mkdir(parents=True)
    stage.write_bytes(b"staged manifest")
    baseline = request["production_baseline"].copy()
    report = {
        "result": "fail" if damage == "result" else "pass",
        "baseline": baseline,
        "candidate_manifest_sha256": incident.sha(stage.read_bytes()),
    }
    if damage in baseline:
        baseline[damage] = "different"
    if damage != "missing":
        Path("dist/updates-check.json").write_bytes(canonical_json_bytes(report))
    if damage == "candidate":
        stage.write_bytes(b"different manifest")
    if damage == "valid":
        assert handoff.checked_baseline(request) == request["production_baseline"]
    else:
        with pytest.raises((ValueError, FileNotFoundError)):
            handoff.checked_baseline(request)


@pytest.mark.parametrize(
    "damage",
    [
        "valid",
        "missing-file",
        "tampered",
        "different-producer",
        "different-tree",
        "changed-request",
        "forged-receipt",
        "late-upload",
        "partial",
        "new-attempt",
        "other-hold",
        "duplicate-old",
        "missing-old",
        "different-row",
        "replay",
        "wrong-request",
        "wrong-manifest",
        "alternate",
        "late-job",
        "late-status",
    ],
)
def test_protected_handoff(
    evidence_setup: tuple[Any, ...],  # noqa: F811
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    damage: str,
) -> None:
    """Capture/read back real files, compare durable reports and walk the ordinary global guard."""
    _, api, _, fixture, _, _ = evidence_setup
    original: PublicationResult = fixture
    old = original.published.candidate.producer
    producer = old.model_copy(
        update={
            "run_id": old.run_id + 1,
            "run_attempt": 1,
            "source_sha": HEAD,
            "workflow_sha": HEAD,
        }
    )
    body = original.model_dump(mode="json")
    candidate = body["published"]["candidate"]
    candidate["producer"] = producer.model_dump(mode="json")
    candidate["source_sha"] = HEAD
    for field in ("release_artifact", "site_artifact"):
        candidate[field]["producer"] = candidate["producer"]
        candidate[field]["name"] = f"{field.split('_')[0]}-{producer.run_id}-1"
    candidate["site_manifest_sha256"] = handoff.SITE_DIGEST
    candidate["declaration"]["release_version"] = handoff.SUCCESSOR
    request = candidate["declaration"]["publication_request"]
    request.update(issue_number=incident.ISSUE_NUMBER, previous_release_sha=incident.SOURCE)
    successor = PublicationResult.model_validate_json(json.dumps(body))
    rows = api.deployments[:1]
    row = rows[0]
    monkeypatch.setattr(incident, "REPOSITORY", old.repository)
    monkeypatch.setattr(incident, "DEPLOYMENT_ID", row["id"])
    monkeypatch.setattr(incident, "MANAGED_ROW_SHA256", incident.sha(canonical_json_bytes(row)))
    original_bytes = {
        name: name.encode() for name in ("upload.zip", "promotion.zip", "canonical.zip")
    }

    def digest(name: str) -> FileDigest:
        return FileDigest(size=len(original_bytes[name]), sha256=incident.sha(original_bytes[name]))

    upload = incident.UPLOAD_ARTIFACT.model_copy(update={"digest": digest("upload.zip")})
    monkeypatch.setattr(incident, "UPLOAD_ARTIFACT", upload)
    original = original.model_copy(
        update={
            "promotion_artifact": original.promotion_artifact.model_copy(
                update={"digest": digest("promotion.zip")}
            ),
            "published": original.published.model_copy(update={"archive": digest("canonical.zip")}),
        }
    )
    execution = {"job": {"id": incident.JOB_ID, "conclusion": "cancelled"}}
    deployments = {
        "rows": rows.copy(),
        "actions_statuses": [{"state": "error"}],
        "managed_statuses": [],
    }
    observation = {**execution, **deployments, "publication": original.model_dump(mode="json")}
    monkeypatch.setattr(incident, "original_publication", lambda: original)
    monkeypatch.setattr(incident, "inspect_cancellation", Mock(return_value=observation))
    monkeypatch.setattr(incident, "check_execution", lambda: execution)
    monkeypatch.setattr(incident, "check_deployments", Mock(return_value=deployments))
    monkeypatch.setattr(incident, "require_original_attempt", lambda: None)
    monkeypatch.setattr(handoff, "protected_push", lambda: producer)
    monkeypatch.setattr(handoff, "verify_recorder", Mock())
    monkeypatch.setattr(handoff, "reviewed_subject", Mock(return_value=(HEAD, TREE, DATE)))
    marker = {"production_baseline": {"deployment_id": 71}}
    monkeypatch.setattr(handoff, "reviewed_request", Mock(return_value=marker))
    monkeypatch.setattr(
        handoff, "checked_baseline", Mock(return_value=marker["production_baseline"])
    )
    monkeypatch.setattr(workflow, "git", Mock(return_value=TREE))
    monkeypatch.setenv("GITHUB_JOB", "publication")
    monkeypatch.setattr(handoff, "verify_published_release_source", Mock(return_value=None))

    def fetch(_: str, path: Path, **kwargs: Any) -> None:
        assert kwargs["digest"] == digest(path.name).sha256
        path.write_bytes(original_bytes[path.name])

    monkeypatch.setattr(handoff, "download", fetch)
    archive = original.published
    asset = dict(
        id=archive.asset_id,
        name=archive.asset_name,
        digest="sha256:" + archive.archive.sha256,
        size=archive.archive.size,
        state="uploaded",
    )
    monkeypatch.setattr(
        workflow,
        "read_object",
        Mock(return_value=dict(id=archive.release_id, draft=False, prerelease=False)),
    )

    def get_rows(url: str) -> list[dict[str, Any]]:
        return [asset] if "/assets?" in url else rows

    monkeypatch.setattr(workflow, "read_rows", get_rows)
    packet = tmp_path / "checkpoint"
    handoff.capture(packet)
    monkeypatch.setenv("GITHUB_JOB", "deploy")
    ref: ArtifactRef = original.promotion_artifact.model_copy(update={"producer": producer})
    monkeypatch.setattr(handoff, "checkpoint", Mock(return_value=ref))

    def copy_packet(_: ArtifactRef, dest: Path) -> None:
        shutil.copytree(packet, dest, dirs_exist_ok=True)

    monkeypatch.setattr(handoff, "download_actions_artifact", copy_packet)
    reports = handoff.checkpoint_reports(producer)
    receipt = OperationReceipt(
        phase="publication",
        state="published",
        producer=producer,
        publication=successor,
        upload=None,
        verification_sha256=None,
        error=None,
    )
    monkeypatch.setattr(
        handoff, "read_preupload_evidence", Mock(return_value=((receipt, reports),))
    )
    if damage == "missing-file":
        (packet / "upload.zip").unlink()
    elif damage == "tampered":
        (packet / "promotion.zip").write_bytes(b"altered")
    elif damage in ("different-tree", "different-producer"):
        manifest = json.loads((packet / "manifest.json").read_bytes())
        if damage == "different-tree":
            manifest["tree"] = HEAD
        else:
            manifest["producer"]["run_id"] += 1
        (packet / "manifest.json").write_bytes(canonical_json_bytes(manifest))
    elif damage == "changed-request":
        monkeypatch.setattr(
            handoff, "reviewed_request", Mock(return_value={**marker, "another": 1})
        )
    elif damage == "forged-receipt":
        reports["cancellation-693.json"] = b"{}"
    elif damage in ("late-upload", "partial"):
        monkeypatch.setattr(
            incident, "original_publication", Mock(side_effect=ValueError("late evidence"))
        )
    elif damage == "new-attempt":
        monkeypatch.setattr(
            incident, "require_original_attempt", Mock(side_effect=ValueError("new attempt"))
        )
    elif damage == "late-job":
        execution["job"]["conclusion"] = "success"
    elif damage == "late-status":
        deployments["managed_statuses"].append({"state": "in_progress"})
    elif damage == "other-hold":
        rows.append(dict(row, id=row["id"] + 1))
    elif damage == "duplicate-old":
        rows.append(row)
    elif damage == "missing-old":
        rows.clear()
    elif damage == "different-row":
        row["description"] = "changed"
    elif damage == "replay":
        monkeypatch.setattr(
            handoff, "protected_push", lambda: producer.model_copy(update={"run_attempt": 2})
        )
    elif damage in ("wrong-request", "wrong-manifest", "alternate"):
        if damage == "wrong-request":
            request["issue_number"] += 1
        elif damage == "wrong-manifest":
            candidate["site_manifest_sha256"] = "f" * 64
        else:
            candidate["declaration"]["release_version"] = "2026-general.147"
        successor = PublicationResult.model_validate_json(json.dumps(body))
    if damage == "valid":
        workflow.require_no_unverified_uploads(old.repository, successor=successor)
    else:
        with pytest.raises(ValueError):
            workflow.require_no_unverified_uploads(old.repository, successor=successor)


def test_checkpoint_output_is_only_from_the_protected_recorder() -> None:
    ci = yaml.safe_load(Path(".github/workflows/ci.yml").read_text())
    jobs = ci["jobs"]
    assert "permissions" not in jobs["publication"]
    assert ci["permissions"] == dict.fromkeys(
        ("contents", "actions", "deployments", "pull-requests", "issues"), "read"
    )
    assert "pull-requests" not in jobs["deploy"]["permissions"]
    assert "deployments" not in jobs["publication-evidence"]["permissions"]
    deploy_names = [s.get("name") for s in jobs["deploy"]["steps"]]
    assert deploy_names.index("Recheck published Updates against production") < deploy_names.index(
        "Create owned production deployment"
    )
    assert (
        jobs["deploy"]["timeout-minutes"]
        == "${{ needs.publish.outputs.checkpoint_id != '' && 20 || 10 }}"
    )
    steps = jobs["publication"]["steps"]
    names = [s["name"] for s in steps if "name" in s]
    assert names.index("Preserve candidate-review") < names.index(
        "Check exact cancellation request on the reviewed candidate"
    )
    assert names.index("Preserve publication Updates check") < names.index(
        "Capture original cancellation witnesses before publication"
    )
    assert names.index("Authenticate completed checkpoint before publication") < names.index(
        "Preserve release"
    )
    assert "secrets." not in json.dumps(steps)
    for field, output in (("id", "artifact-id"), ("digest", "artifact-digest")):
        key = f"checkpoint_{field}"
        assert (
            jobs["publication"]["outputs"][key] == "${{ steps.checkpoint.outputs." + output + " }}"
        )
        assert jobs["publish"]["outputs"][key] == "${{ needs.publication.outputs." + key + " }}"
        for job, name in (
            ("deploy", "Create owned production deployment"),
            ("publication-evidence", "Retain publication before deployment"),
        ):
            step = next(s for s in jobs[job]["steps"] if s.get("name") == name)
            assert (
                step["env"][f"SEG_693_CHECKPOINT_{field.upper()}"]
                == "${{ needs.publish.outputs." + key + " }}"
            )


@pytest.mark.parametrize(
    "damage", ["valid", "seal-at-expiry", "late-update", "wrong-id", "wrong-digest", "expired"]
)
def test_immutable_seal_deadline(damage: str, monkeypatch: pytest.MonkeyPatch) -> None:
    producer = incident.ORIGINAL.model_copy(update={"run_attempt": 1})
    ref = ArtifactRef(
        id=74,
        name=f"cancellation-693-{producer.run_id}-1",
        producer=producer,
        digest=FileDigest(size=100, sha256="a" * 64),
    )
    meta: dict[str, Any] = dict(
        id=74,
        name=ref.name,
        digest="sha256:" + ref.digest.sha256,
        size_in_bytes=100,
        expired=False,
        created_at=DATE,
        updated_at=DATE,
    )
    if damage == "seal-at-expiry":
        meta["created_at"] = incident.PROMOTION_EXPIRY
    elif damage == "late-update":
        meta["updated_at"] = incident.PROMOTION_EXPIRY
    elif damage == "wrong-id":
        meta["id"] += 1
    elif damage == "wrong-digest":
        meta["digest"] = "sha256:" + "b" * 64
    elif damage == "expired":
        meta["expired"] = True
    capture = Mock(return_value=ref)
    monkeypatch.setattr(workflow, "capture_artifact", capture)
    monkeypatch.setattr(workflow, "read_object", Mock(return_value=meta))
    if damage == "valid":
        assert handoff.checkpoint(producer) == ref
        assert capture.call_args.kwargs["retry_visibility"] is True
    else:
        with pytest.raises(ValueError):
            handoff.checkpoint(producer)


@pytest.mark.parametrize(
    "damage",
    [
        "valid",
        "dispatch",
        "fork",
        "unprotected",
        "moved-main",
        "rerun",
        "wrong-workflow",
        "wrong-parent",
        "other-pr",
        "other-merged-source",
        "other-merger",
        "invalid-head",
        "unmerged",
        "other-tree",
    ],
)
def test_native_recorder_and_squash_identity(damage: str, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = dict(id=incident.REPOSITORY_ID, full_name=incident.REPOSITORY)
    source = "d" * 40
    producer = incident.ORIGINAL.model_copy(
        update={"run_id": 812, "run_attempt": 1, "workflow_sha": source, "source_sha": source}
    )
    branch = dict(
        protected=damage != "unprotected",
        commit={"sha": TREE if damage == "moved-main" else source},
    )
    run = dict(
        id=812,
        run_attempt=2 if damage == "rerun" else 1,
        workflow_id=9 if damage == "wrong-workflow" else incident.WORKFLOW_ID,
        path=incident.WORKFLOW,
        event="push",
        head_branch="main",
        head_sha=source,
        repository=repo,
        head_repository={"id": 0, "full_name": "other/fork"} if damage == "fork" else repo,
    )
    pr = dict(
        number=796 if damage == "other-pr" else 797,
        merged=damage != "unmerged",
        merge_commit_sha=TREE if damage == "other-merged-source" else source,
        base={"sha": incident.SOURCE, "ref": "main", "repo": repo},
        head={"sha": "other" if damage == "invalid-head" else HEAD, "repo": repo},
        merged_by={"id": 9 if damage == "other-merger" else handoff.OWNER, "type": "User"},
        user={"id": handoff.OWNER},
        merged_at=DATE,
    )
    commits = {"sha": HEAD, "tree": {"sha": HEAD if damage == "other-tree" else TREE}}
    endpoints = {
        "/branches/main": branch,
        "/actions/runs/812": run,
        "/pulls/797": pr,
        "/git/commits/" + HEAD: commits,
    }

    def read(path: str) -> dict[str, Any]:
        return endpoints[path.removeprefix(handoff.ROOT)]

    def git(_: Path, *args: str) -> str:
        if args == ("rev-parse", "HEAD"):
            return source
        if args == ("rev-parse", f"{source}^{{tree}}"):
            return TREE
        if args[0] == "show":
            return HEAD if damage == "wrong-parent" else incident.SOURCE
        assert args[0] == "diff"
        return ""

    monkeypatch.setattr(workflow, "read_object", read)
    monkeypatch.setattr(workflow, "git", git)
    monkeypatch.setattr(incident, "check_inspector_context", Mock())
    monkeypatch.setattr(handoff, "current_producer", Mock(return_value=producer))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch" if damage == "dispatch" else "push")
    if damage == "valid":
        assert handoff.reviewed_subject(handoff.protected_push()) == (HEAD, TREE, DATE)
    else:
        with pytest.raises(ValueError):
            handoff.reviewed_subject(handoff.protected_push())


@pytest.mark.parametrize(
    "completed,conclusion,ok",
    [
        ("2026-12-13T17:23:03Z", "success", True),
        ("2026-12-13T17:23:04Z", "success", False),
        ("2026-12-13T17:23:05Z", "success", False),
        ("2026-12-13T17:23:00Z", "skipped", False),
    ],
)
def test_server_completion_of_protected_readback(
    completed: str, conclusion: str, ok: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    producer = incident.ORIGINAL.model_copy(update={"run_attempt": 1})
    job = dict(
        name="Publication build",
        run_attempt=1,
        run_id=producer.run_id,
        head_sha=producer.source_sha,
        status="completed",
        conclusion="success",
        steps=[
            dict(
                name=handoff.SEAL_STEP,
                status="completed",
                conclusion=conclusion,
                completed_at=completed,
            )
        ],
    )
    monkeypatch.setattr(workflow, "read_rows", Mock(return_value=[job]))
    if ok:
        handoff.verify_recorder(producer)
    else:
        with pytest.raises(ValueError):
            handoff.verify_recorder(producer)


def test_seal_finishing_after_deadline_blocks_publication(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_JOB", "publication")
    monkeypatch.setattr(handoff, "protected_push", Mock(return_value=incident.ORIGINAL))

    monkeypatch.setattr(handoff, "reviewed_subject", Mock(return_value=(HEAD, TREE, DATE)))

    def complete_readback(_: Any, *, subject: tuple[str, str, str]) -> dict[str, bytes]:
        assert subject == (HEAD, TREE, DATE)
        monkeypatch.setattr(incident, "PROMOTION_EXPIRY", "2000-01-01T00:00:00Z")
        return {}

    monkeypatch.setattr(handoff, "checkpoint_reports", complete_readback)
    with pytest.raises(ValueError, match="readback missed"):
        handoff.seal()

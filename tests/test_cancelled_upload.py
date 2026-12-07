"""Replay the #693 GitHub evidence offline. Inspection must never grant admission."""

from __future__ import annotations

import copy
import json
import zipfile
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
import yaml
from typer.testing import CliRunner

from election_guide.hosting import promotion
from election_guide.release import cancelled_upload as cancel
from election_guide.release import evidence, workflow
from election_guide.release.automation_cli import app
from election_guide.release.automation_models import ArtifactRef, FileDigest, PublicationResult
from election_guide.serialization import canonical_json_bytes
from tests.test_release_evidence import (
    evidence_setup,  # noqa: F401 # pyright: ignore[reportUnusedImport]
    operation,
    promotion_setup,  # noqa: F401 # pyright: ignore[reportUnusedImport]
    setup_publication,  # noqa: F401 # pyright: ignore[reportUnusedImport]
)


def execution() -> tuple[dict[str, Any], dict[str, Any]]:
    producer = cancel.ORIGINAL
    repo = {"id": cancel.REPOSITORY_ID, "full_name": producer.repository}
    run: dict[str, Any] = dict(
        id=producer.run_id,
        run_attempt=producer.run_attempt,
        head_sha=producer.workflow_sha,
        head_branch="main",
        status="completed",
        conclusion="cancelled",
        workflow_id=cancel.WORKFLOW_ID,
        path=cancel.WORKFLOW,
        event="push",
        repository=repo,
        head_repository=repo,
        run_started_at="2026-10-16T09:00:00Z",
    )
    job = dict(
        id=cancel.JOB_ID,
        name=cancel.JOB_NAME,
        workflow_name="CI",
        run_id=producer.run_id,
        run_attempt=producer.run_attempt,
        head_sha=producer.workflow_sha,
        head_branch="main",
        status="completed",
        conclusion="cancelled",
        steps=[
            dict(number=n, name=name, conclusion=state, status="completed")
            for n, name, state in cancel.STEPS
        ],
    )
    return run, job


@pytest.mark.parametrize(
    "damage",
    [
        "exact",
        "fork",
        "repo-id",
        "workflow",
        "branch",
        "run",
        "attempt",
        "job",
        "other-job",
        "duplicate-job",
        "missing-upload",
        "duplicate-upload",
        "reordered",
        "success",
        "cancelled",
        "failure",
        "uncompleted",
        "create-success",
        "extra-credential-step",
        "post-step",
    ],
)
def test_original_execution(damage: str, monkeypatch: pytest.MonkeyPatch) -> None:
    run, job = execution()
    jobs = [job]
    steps = job["steps"]
    if damage == "fork":
        run["head_repository"] = {"id": 12, "full_name": "example/fork"}
    elif damage == "repo-id":
        run["repository"]["id"] += 1
    elif damage == "workflow":
        run["workflow_id"] += 1
    elif damage == "branch":
        run["head_branch"] = "topic"
    elif damage == "run":
        job["run_id"] += 1
    elif damage == "attempt":
        job["run_attempt"] += 1
    elif damage == "job":
        job["id"] += 1
    elif damage == "other-job":
        job["name"] = "Preview"
    elif damage == "duplicate-job":
        jobs.append(dict(job, id=12))
    elif damage == "missing-upload":
        steps.pop(17)
    elif damage == "duplicate-upload":
        steps[18] = steps[17]
    elif damage == "reordered":
        steps[16], steps[17] = steps[17], steps[16]
    elif damage in {"success", "cancelled", "failure"}:
        steps[17]["conclusion"] = damage
    elif damage == "uncompleted":
        steps[17]["status"] = "in_progress"
    elif damage == "create-success":
        steps[16]["conclusion"] = "success"
    elif damage == "extra-credential-step":
        steps.insert(17, dict(steps[17], name="Upload with credentials", conclusion="success"))
    elif damage == "post-step":
        steps[-2]["name"] = "Post upload"

    monkeypatch.setattr(workflow, "read_object", Mock(return_value=run))
    monkeypatch.setattr(workflow, "read_rows", Mock(return_value=jobs))
    if damage == "exact":
        cancel.check_execution()
    else:
        with pytest.raises(ValueError):
            cancel.check_execution()


def test_audited_steps_and_sole_secret_binding() -> None:
    # Digest of the ordered number/name/conclusion projection from the preserved jobs GET.
    assert cancel.sha(canonical_json_bytes(cancel.STEPS)) == (
        "cc04c34f3378ea1c50ce2eaacbaffba4748fdc95316fcaf8f2ad9d97da0245c7"
    )
    recipe = yaml.safe_load(workflow.git(Path.cwd(), "show", f"{cancel.SOURCE}:{cancel.WORKFLOW}"))
    (upload,) = (
        s for s in recipe["jobs"]["deploy"]["steps"] if s.get("name") == "Deploy production site"
    )
    assert upload.pop("env") == {
        key: "${{ secrets." + key + " }}"
        for key in ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN")
    }
    assert "secrets" not in json.dumps(recipe).lower()


@pytest.mark.parametrize("pin", ["SOURCE_TREE", "WORKFLOW_BLOB"])
def test_unknown_credential_route(pin: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cancel, pin, "f" * 40)
    with pytest.raises(ValueError, match="credential route"):
        cancel.check_execution()


@pytest.mark.parametrize(
    "damage",
    [
        "exact",
        "reversed",
        "managed-only",
        "extra-row",
        "duplicate-row",
        "changed-native",
        "managed-status",
        "native-status",
        "wrong-job-link",
        "unexpected-report",
        "partial-evidence",
        "attempt-changes",
        "individual-expiry",
        "individual-repo",
        "later-attempt",
        "expired",
        "deadline",
        "different-expiry",
        "duplicate-artifact",
        "wrong-repo",
        "wrong-promotion",
        "wrong-wrapper",
        "wrong-member",
        "local-only",
    ],
)
def test_inspection_and_admission(
    evidence_setup: tuple[Any, ...],  # noqa: F811
    damage: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Use the repository's fixture service. Only synthetic bytes can reach this transport."""
    _, api, _, fixture_publication, _, root = evidence_setup
    publication: PublicationResult = fixture_publication
    producer = publication.published.candidate.producer
    wrapper = root / "upload.zip"
    with zipfile.ZipFile(wrapper, "w") as archive:
        name = "upload.json" if damage == "wrong-member" else "deployment.json"
        archive.writestr(name, json.dumps({"id": 50}))
    upload = ArtifactRef(
        producer=producer,
        id=70,
        name="upload-100-2",
        digest=FileDigest(size=wrapper.stat().st_size, sha256=cancel.sha(wrapper.read_bytes())),
    )
    site = root / "promotion.zip"
    site.write_bytes(b"synthetic promotion bytes")
    promotion_ref = publication.promotion_artifact.model_copy(
        update={
            "digest": FileDigest(size=site.stat().st_size, sha256=cancel.sha(site.read_bytes()))
        }
    )
    publication = publication.model_copy(update={"promotion_artifact": promotion_ref})
    api.deployments[0]["payload"] = evidence.deployment_payload(publication)
    native: dict[str, Any] = {
        "id": 51,
        "sha": producer.source_sha,
        "environment": "production",
        "payload": {},
    }
    api.deployments.append(native)
    api.statuses[51] = [
        {"state": state, "log_url": "https://example.invalid/runs/100/job/101"}
        for state in ("error", "in_progress", "queued", "waiting")
    ]

    def digest(value: Any) -> str:
        return cancel.sha(canonical_json_bytes(value))

    # Substitute all incident pins together. The production pins are never taken from inputs.
    pins = {
        "REPOSITORY": producer.repository,
        "SOURCE": producer.source_sha,
        "ORIGINAL": producer,
        "ISSUE_NUMBER": 550,
        "RELEASE_VERSION": "primary.2",
        "DEPLOYMENT_ID": 50,
        "ACTIONS_DEPLOYMENT_ID": 51,
        "UPLOAD_ARTIFACT": upload,
        "PUBLICATION_SHA256": digest(publication.model_dump(mode="json")),
        "MANAGED_ROW_SHA256": digest(api.deployments[0]),
        "ACTIONS_ROW_SHA256": digest(native),
        "ACTIONS_STATUSES_SHA256": digest(api.statuses[51]),
        "PROMOTION_EXPIRY": "2000-01-01T00:00:00Z"
        if damage == "deadline"
        else "2099-01-01T00:00:00Z",
        "UPLOAD_EXPIRY": "2099-01-01T00:10:00Z",
    }
    for key, value in pins.items():
        monkeypatch.setattr(cancel, key, value)
    monkeypatch.setattr(
        workflow, "git", Mock(side_effect=[cancel.SOURCE_TREE, cancel.WORKFLOW_BLOB])
    )
    run, job = execution()
    run["repository"] = run["head_repository"] = {
        "id": cancel.REPOSITORY_ID,
        "full_name": producer.repository,
    }
    attempt_url = f"repos/{producer.repository}/actions/runs/100"
    read: dict[str, Any] = {
        attempt_url: dict(run, run_attempt=3) if damage == "later-attempt" else run,
        attempt_url + "/attempts/2": run,
        attempt_url + "/attempts/2/jobs?per_page=100": [{"jobs": [job]}],
    }
    artifacts: list[dict[str, Any]] = []
    for ref, expiry in ((upload, cancel.UPLOAD_EXPIRY), (promotion_ref, cancel.PROMOTION_EXPIRY)):
        meta = dict(
            id=ref.id,
            name=ref.name,
            size_in_bytes=ref.digest.size,
            digest="sha256:" + ref.digest.sha256,
            expired=False,
            created_at=run["run_started_at"],
            expires_at=expiry,
            workflow_run=dict(
                id=producer.run_id,
                head_branch="main",
                head_sha=producer.source_sha,
                repository_id=cancel.REPOSITORY_ID,
                head_repository_id=cancel.REPOSITORY_ID,
            ),
        )
        artifacts.append(meta)
        read[f"repos/{producer.repository}/actions/artifacts/{ref.id}"] = copy.deepcopy(meta)
    read[attempt_url + "/artifacts?per_page=100"] = [{"artifacts": artifacts}]
    reports = (
        {"upload-report.json": canonical_json_bytes({"returncode": 0})}
        if damage == "unexpected-report"
        else {}
    )
    evidence.retain_evidence(operation(publication), issue_number=550, reports=reports)

    individual = read[f"repos/{producer.repository}/actions/artifacts/{promotion_ref.id}"]
    if damage == "partial-evidence":
        evidence.retain_v1_evidence(
            operation(publication, phase="deployment", state="failed", error="uncertain"),
            issue_number=550,
            reports={},
        )
        api.comments.pop()  # The seal is missing. All original publication evidence remains.
    elif damage == "individual-expiry":
        individual["expires_at"] = cancel.UPLOAD_EXPIRY
    elif damage == "individual-repo":
        individual["workflow_run"]["head_repository_id"] = 1
    elif damage == "reversed":
        api.deployments.reverse()
    elif damage == "managed-only":
        api.deployments.pop()
    elif damage == "extra-row":
        api.deployments.append(dict(native, id=52))
    elif damage == "duplicate-row":
        api.deployments.append(native)
    elif damage == "changed-native":
        native["payload"] = "unexpected"
    elif damage == "managed-status":
        api.statuses[50].append({"state": "error"})
    elif damage == "native-status":
        api.statuses[51].reverse()
    elif damage == "wrong-job-link":
        api.statuses[51][0]["log_url"] += "/other"
    elif damage == "expired":
        artifacts[0]["expired"] = True
    elif damage == "different-expiry":
        artifacts[1]["expires_at"] = cancel.UPLOAD_EXPIRY
    elif damage == "duplicate-artifact":
        artifacts.append(dict(artifacts[1], id=71))
    elif damage == "wrong-repo":
        artifacts[1]["workflow_run"]["head_repository_id"] = 1
    elif damage == "wrong-promotion":
        site.write_bytes(b"other")
    elif damage == "wrong-wrapper":
        wrapper.write_bytes(b"other")

    def get(command: list[str], failure: str) -> str:
        assert "--method" not in command
        if damage == "attempt-changes" and "/statuses?" in command[2]:
            read[attempt_url] = dict(run, run_attempt=3)
        if command[2] in read:
            return json.dumps(read[command[2]])
        return api.run(command, failure)

    for module in (workflow, promotion, evidence):
        monkeypatch.setattr(module, "run_gh", get)
    for key, value in {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "push",
        "GITHUB_REF": "refs/heads/main",
        "GH_TOKEN": "" if damage == "local-only" else "fixture",
        "GITHUB_WORKFLOW_REF": f"{producer.repository}/{cancel.WORKFLOW}@refs/heads/main",
    }.items():
        monkeypatch.setenv(key, value)
    result = CliRunner().invoke(
        app,
        [
            "inspect-preupload-cancellation",
            "--wrapper",
            str(wrapper),
            "--promotion-wrapper",
            str(site),
        ],
    )
    if damage in {"exact", "reversed"}:
        assert result.exit_code == 0, result.output
        assert "Historical observation only" in result.output
        with pytest.raises(ValueError, match="unverified"):
            workflow.require_no_unverified_uploads(producer.repository)
        with pytest.raises(ValueError, match="verification-only"):
            workflow.create_deployment(publication)
    else:
        assert result.exit_code == 1 and "release automation failed:" in result.output
        assert "Historical observation only" not in result.output

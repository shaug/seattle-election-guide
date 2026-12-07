"""Inspect the #693 GitHub execution boundary. This claim carries no upload admission."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from election_guide.hosting.promotion import verify_actions_artifact
from election_guide.release import workflow
from election_guide.release.automation_models import (
    ArtifactRef,
    FileDigest,
    Producer,
    PublicationResult,
)
from election_guide.release.evidence import (
    load_verified_receipts,
    read_preupload_evidence,
    validate_deployment,
)
from election_guide.release.preupload import sha, validate_metadata, wrapper_members
from election_guide.serialization import canonical_json_bytes

REPOSITORY = "shaug/seattle-election-guide"
ISSUE_NUMBER = 693
RELEASE_VERSION = "2026-general.145"
REPOSITORY_ID = 1306017740
WORKFLOW = ".github/workflows/ci.yml"
WORKFLOW_ID = 316339791
SOURCE = "6611026767adcad8e146c6d9e8596bc29cedb4f0"
SOURCE_TREE = "c713e09cc3461d6a7c61231aed223a4b42a93bb1"
WORKFLOW_BLOB = "ec9568f52b52fa7323879bfd5a5450d3e03ddcc4"
ORIGINAL = Producer(
    repository=REPOSITORY, source_sha=SOURCE, workflow_sha=SOURCE, run_id=47675790447, run_attempt=2
)
JOB_ID = 146174960550
JOB_NAME = "Deploy to Cloudflare Pages"
DEPLOYMENT_ID = 8329819908
ACTIONS_DEPLOYMENT_ID = 8329693212
# Canonical JSON of each complete, authenticated deployment object. This pins
# the managed bot and payload, and the empty-payload main-ref row created by
# shaug (52272) via GitHub's github-actions app (15368, owner 9919).
MANAGED_ROW_SHA256 = "ac98a9c08b5a818b57a79736ef17c5ee0d60b7b2a643b3bf550a3b258833913f"
ACTIONS_ROW_SHA256 = "b9c351d0672fac49a6003756ac57d073e2a5a351dc32af41150f3b5dec1c1c63"
# The complete status objects, newest first: error, in_progress, queued, waiting.
# All four target_url and log_url pairs name ORIGINAL.run_id and JOB_ID.
ACTIONS_STATUSES_SHA256 = "10036c5318062fc3c723f55a8b685141e407231c160a11f515eae4d2e17783d9"
PUBLICATION_SHA256 = "933d5b06265f5b373478cd896bc9655da08763189889727f6bde64a80931a2d1"
UPLOAD_ARTIFACT = ArtifactRef(
    producer=ORIGINAL,
    id=16000317733,
    name="upload-47675790447-2",
    digest=FileDigest(
        sha256="f151e5a66ccb61e8169495328d915b3546b7223ad73272dd27fb324eb0b9fb8c", size=169
    ),
)

# The tree and workflow blob bind the sole credential route. The job API supplies
# runner-generated identities and the observed outcome, including post-action steps.
STEPS = (
    (1, "Set up job", "success"),
    (2, "Run actions/checkout@v4", "success"),
    (3, "Validate captured checkout before installing code", "success"),
    (4, "Run astral-sh/setup-uv@v6", "success"),
    (5, "Install Python", "success"),
    (6, "Install locked dependencies", "success"),
    (7, "Run actions/setup-node@v4", "success"),
    (8, "Install pinned Wrangler", "success"),
    (9, "Verify Wrangler version", "success"),
    (10, "Download captured publication", "success"),
    (11, "Download canonical promotion site", "success"),
    (12, "Verify canonical promotion", "success"),
    (13, "Require every declared release to be published", "success"),
    (14, "Final selection and switch admission", "success"),
    (15, "Recheck published Updates against production", "success"),
    (16, "Preserve deployment Updates check", "success"),
    (17, "Create owned production deployment", "cancelled"),
    (18, "Deploy production site", "skipped"),
    (19, "Preserve upload", "success"),
    (36, "Post Run actions/setup-node@v4", "skipped"),
    (37, "Post Run astral-sh/setup-uv@v6", "skipped"),
    (38, "Post Run actions/checkout@v4", "success"),
    (39, "Complete job", "success"),
)


# The earlier expiry is the deadline for *both* source witnesses.
UPLOAD_EXPIRY = "2026-12-13T17:33:55Z"
PROMOTION_EXPIRY = "2026-12-13T17:23:04Z"


def require_fields(row: Any, **expected: Any) -> None:
    if not isinstance(row, dict):
        raise ValueError("missing cancellation evidence")
    fields = cast(dict[str, Any], row)
    if any(type(fields.get(k)) is not type(v) or fields[k] != v for k, v in expected.items()):
        raise ValueError("cancellation evidence differs from the audited execution")


def require_original_attempt() -> None:
    latest = workflow.read_object(f"repos/{REPOSITORY}/actions/runs/{ORIGINAL.run_id}")
    require_fields(latest, id=ORIGINAL.run_id, run_attempt=ORIGINAL.run_attempt)


def check_execution() -> dict[str, Any]:
    if (
        workflow.git(Path.cwd(), "rev-parse", f"{SOURCE}^{{tree}}") != SOURCE_TREE
        or workflow.git(Path.cwd(), "rev-parse", f"{SOURCE}:{WORKFLOW}") != WORKFLOW_BLOB
    ):
        raise ValueError("original credential route differs from the audited tree or workflow")
    attempt = f"repos/{REPOSITORY}/actions/runs/{ORIGINAL.run_id}/attempts/{ORIGINAL.run_attempt}"
    require_original_attempt()
    run = workflow.read_object(attempt)
    terminal = dict(head_sha=SOURCE, head_branch="main", status="completed", conclusion="cancelled")
    require_fields(
        run,
        id=ORIGINAL.run_id,
        run_attempt=ORIGINAL.run_attempt,
        event="push",
        workflow_id=WORKFLOW_ID,
        path=WORKFLOW,
        **terminal,
    )
    for key in ("repository", "head_repository"):
        require_fields(run.get(key), id=REPOSITORY_ID, full_name=REPOSITORY)
    jobs = [
        job
        for job in workflow.read_rows(f"{attempt}/jobs?per_page=100", "jobs")
        if job.get("name") == JOB_NAME or job.get("id") == JOB_ID
    ]
    if len(jobs) != 1:
        raise ValueError("missing or duplicate original deploy job")
    job = jobs[0]
    require_fields(
        job,
        id=JOB_ID,
        name=JOB_NAME,
        workflow_name="CI",
        run_id=ORIGINAL.run_id,
        run_attempt=ORIGINAL.run_attempt,
        **terminal,
    )
    steps = job.get("steps")
    if not isinstance(steps, list) or len(cast(list[Any], steps)) != len(STEPS):
        raise ValueError("missing or unexpected original deploy steps")
    for step, (number, name, conclusion) in zip(cast(list[Any], steps), STEPS, strict=True):
        require_fields(step, number=number, name=name, status="completed", conclusion=conclusion)

    return {"attempt": run, "job": job}


def check_deployments(publication: PublicationResult) -> dict[str, Any]:
    root = f"repos/{REPOSITORY}/deployments"
    rows = workflow.read_rows(f"{root}?sha={SOURCE}&environment=production&per_page=100")
    by_digest = {sha(canonical_json_bytes(row)): row for row in rows}
    if len(rows) != 2 or by_digest.keys() != {MANAGED_ROW_SHA256, ACTIONS_ROW_SHA256}:
        raise ValueError("expected the original managed and Actions environment deployments")
    validate_deployment(by_digest[MANAGED_ROW_SHA256], publication)
    if workflow.read_rows(f"{root}/{DEPLOYMENT_ID}/statuses?per_page=100"):
        raise ValueError("original intent has deployment statuses")
    statuses = workflow.read_rows(f"{root}/{ACTIONS_DEPLOYMENT_ID}/statuses?per_page=100")
    if sha(canonical_json_bytes(statuses)) != ACTIONS_STATUSES_SHA256:
        raise ValueError("original Actions environment status history differs")

    return {"rows": rows, "managed_statuses": [], "actions_statuses": statuses}


def check_inspector_context() -> None:
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("GITHUB_WORKFLOW_REF") != f"{REPOSITORY}/{WORKFLOW}@refs/heads/main"
        or os.environ.get("GITHUB_REF") != "refs/heads/main"
        or os.environ.get("GITHUB_EVENT_NAME") not in {"push", "workflow_dispatch"}
        or not os.environ.get("GH_TOKEN")
    ):
        raise ValueError("cancellation inspection requires authenticated main release automation")


def original_publication() -> PublicationResult:
    receipts = load_verified_receipts(
        repository=REPOSITORY,
        issue_number=ISSUE_NUMBER,
        release_version=RELEASE_VERSION,
        source_sha=SOURCE,
    )
    if len(receipts) != 1 or receipts[0].phase != "publication" or receipts[0].state != "published":
        raise ValueError("expected only the original durable publication")
    receipt = receipts[0]
    publication = receipt.publication
    if (
        receipt.upload is not None
        or receipt.verification_sha256 is not None
        or receipt.error is not None
        or receipt.producer != ORIGINAL
        or publication.published.candidate.producer != ORIGINAL
        or sha(canonical_json_bytes(publication.model_dump(mode="json"))) != PUBLICATION_SHA256
        or read_preupload_evidence(publication) != ((receipt, {}),)
    ):
        raise ValueError("conflicting publication or later source evidence")

    return publication


def inspect_cancellation(wrapper: Path, promotion_wrapper: Path) -> dict[str, Any]:
    check_inspector_context()
    execution = check_execution()
    publication = original_publication()
    root = f"repos/{REPOSITORY}"
    metadata: list[dict[str, Any]] = []
    artifacts = workflow.read_rows(
        f"{root}/actions/runs/{ORIGINAL.run_id}/artifacts?per_page=100", "artifacts"
    )
    for ref, expiry in (
        (UPLOAD_ARTIFACT, UPLOAD_EXPIRY),
        (publication.promotion_artifact, PROMOTION_EXPIRY),
    ):
        matches = [
            row for row in artifacts if row.get("name") == ref.name or row.get("id") == ref.id
        ]
        if len(matches) != 1:
            raise ValueError("original artifact missing or ambiguous")
        validate_metadata(ref, matches[0])
        require_fields(matches[0], expires_at=expiry)
        require_fields(
            matches[0]["workflow_run"],
            repository_id=REPOSITORY_ID,
            head_repository_id=REPOSITORY_ID,
        )
        verify_actions_artifact(ref, listed_metadata=matches[0])
        metadata.append(matches[0])
    with wrapper.open("rb") as stream:
        content = stream.read(UPLOAD_ARTIFACT.digest.size + 1)
    member = wrapper_members(UPLOAD_ARTIFACT, content, expected=frozenset({"deployment.json"}))
    if json.loads(member["deployment.json"]) != {"id": DEPLOYMENT_ID}:
        raise ValueError("authenticated wrapper identifies a different intent")
    deployments = check_deployments(publication)
    promotion = publication.promotion_artifact
    with promotion_wrapper.open("rb") as stream:
        content = stream.read(promotion.digest.size + 1)
    if len(content) != promotion.digest.size or sha(content) != promotion.digest.sha256:
        raise ValueError("retained promotion differs from the original artifact")
    require_original_attempt()
    if datetime.now(UTC) >= datetime.fromisoformat(PROMOTION_EXPIRY):
        raise ValueError("first source witness deadline has passed")
    return {
        **execution,
        **deployments,
        "artifacts": metadata,
        "publication": publication.model_dump(mode="json"),
    }

"""Authenticate the two #693 decisions without granting a release or handling private keys."""

from __future__ import annotations

import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from election_guide.release import cancelled_upload as incident
from election_guide.release import workflow
from election_guide.release.automation_models import OperationalRecord, Sha256
from election_guide.release.preupload import sha
from election_guide.serialization import canonical_json_bytes

ROOT = f"repos/{incident.REPOSITORY}"
PR = 797
OWNER = 52272
KEY_ID = 1241342
PUBLIC_KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAINGrNc5Kv9zer9kFGzQhrZghr8nuT+fTAh8KSG/738aX"
SITE = "config/hosting/site.yaml"
SITE_DIGEST = "aac34e544f9f79190693129237eef9f505f7cbb023cd87ec30bffcbdd7a31638"
REVIEW = "SEG-693 independent observation v1"
MANDATE = "SEG-693 owner decision v1"
CAPTURE = "seg-693-evidence-v1"
ACTIVATE = "seg-693-successor-v1"


class OwnerDecision(OperationalRecord):
    reviewed_at: str
    review_sha256: Sha256
    capture_signature: str
    successor_signature: str


def review_text(head: str, tree: str) -> str:
    if not all(re.fullmatch(r"[0-9a-f]{40}", value) for value in (head, tree)):
        raise ValueError("invalid reviewed head or tree")
    return "\n".join(
        (
            REVIEW,
            f"{incident.REPOSITORY} (1306017740), #693, PR #797 head {head}, tree {tree}.",
            f"2026-general.146 from {incident.SOURCE}, site SHA-256 {SITE_DIGEST}.",
            "I checked all 52 certified races, provenance and candidate presentation.",
            "Using independent authorized access I checked run 47675790447/2, job 146174960550,",
            "intent 8329819908, Actions row 8329693212 and artifacts 16000317733 and 16000325983.",
            "The pinned job skipped step 18, its sole provider uploader. I checked the served .144",
            "manifest and official Pages audit for the intended account and seattle-elections.",
            "For 2026-12-06 UTC I checked the query windows 08:17:30-08:20:30 and 17:15-17:36",
            "(since/before, Pages, ascending, limit 50, all pages). I found the successful",
            "deployment POST at 08:18:37.050 and zero exact-project events in the incident window.",
            "I retained my scoped observations privately. Deletion, ingestion delay and unlogged",
            "event classes limit this corroboration. My finding concerns this job only.",
        )
    )


def signing_bytes(
    head: str, tree: str, reviewed_at: str, review_sha256: str, purpose: str
) -> bytes:
    if (
        purpose not in (CAPTURE, ACTIVATE)
        or not re.fullmatch(r"[0-9a-f]{64}", review_sha256)
        or not reviewed_at.endswith("Z")
        or not (
            datetime.fromisoformat("2026-12-06T17:36:00Z")
            <= datetime.fromisoformat(reviewed_at)
            < datetime.fromisoformat(incident.PROMOTION_EXPIRY)
        )
    ):
        raise ValueError("invalid scoped review time, record digest or decision purpose")
    return canonical_json_bytes(
        {
            "purpose": purpose,
            "review": review_text(head, tree),
            "reviewer": {"login": "shaug", "id": OWNER, "signing_key_id": KEY_ID},
            "reviewed_at": reviewed_at,
            "private_scoped_observation_sha256": review_sha256,
            "custody": "I made this independent review and control this signing operation "
            "separately from the author worker and protected recorder.",
            "recorder": f"{incident.REPOSITORY}/{incident.WORKFLOW}@refs/heads/main:publication",
            "authorization": (
                "I authorize the protected recorder to seal the named original evidence only."
                if purpose == CAPTURE
                else "I authorize only this reviewed successor on its first merged main push, "
                "after the timely protected checkpoint and every ordinary release gate."
            ),
            "deadline": incident.PROMOTION_EXPIRY,
        }
    )


def verify_signature(message: bytes, signature: str, purpose: str) -> None:
    if len(signature) > 2048:
        raise ValueError("oversized #693 decision signature")
    with tempfile.TemporaryDirectory() as directory:
        signers = Path(directory) / "signers"
        signers.write_text(f"shaug {PUBLIC_KEY}\n")
        sig = Path(directory) / "signature"
        sig.write_text(signature)
        verified = subprocess.run(
            [
                "ssh-keygen",
                "-Y",
                "verify",
                "-f",
                str(signers),
                "-I",
                "shaug",
                "-n",
                purpose,
                "-s",
                str(sig),
            ],
            input=message,
            capture_output=True,
            check=False,
        )
        if verified.returncode:
            raise ValueError("invalid owner signature for this #693 decision")


def checked_time(row: dict[str, Any], cutoff: datetime) -> None:
    when = datetime.fromisoformat(row["created_at"])
    if (
        row["updated_at"] != row["created_at"]
        or when > cutoff
        or when >= datetime.fromisoformat(incident.PROMOTION_EXPIRY)
    ):
        raise ValueError("edited or late #693 decision")


def authenticate(head: str, tree: str, cutoff: datetime) -> dict[str, Any]:
    """Only independently retrieved, unedited records for this PR can supply a decision."""
    comments = workflow.read_rows(f"{ROOT}/issues/{PR}/comments?per_page=100")
    owners = [
        row for row in comments if row["user"]["id"] == OWNER and row["body"].startswith(MANDATE)
    ]
    if len(owners) != 1:
        raise ValueError("expected exactly one signed #693 owner decision on PR #797")
    owner = owners[0]
    incident.require_fields(owner["user"], id=OWNER, login="shaug", type="User")
    prefix, _, body = owner["body"].partition("\n")
    if prefix != MANDATE:
        raise ValueError("invalid #693 owner decision heading")
    decision = OwnerDecision.model_validate_json(body)
    checked_time(owner, cutoff)
    if datetime.fromisoformat(decision.reviewed_at) > datetime.fromisoformat(owner["created_at"]):
        raise ValueError("review time follows the authenticated decision")
    keys = workflow.read_rows("users/shaug/ssh_signing_keys?per_page=100")
    if sum(key.get("id") == KEY_ID and key.get("key") == PUBLIC_KEY for key in keys) != 1:
        raise ValueError("the pinned owner signing key is no longer registered")
    for purpose, signature in (
        (CAPTURE, decision.capture_signature),
        (ACTIVATE, decision.successor_signature),
    ):
        verify_signature(
            signing_bytes(head, tree, decision.reviewed_at, decision.review_sha256, purpose),
            signature,
            purpose,
        )
    return {
        "comment_id": owner["id"],
        "created_at": owner["created_at"],
        "user_id": OWNER,
        "decision": decision.model_dump(mode="json"),
    }


def local_subject(head: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", head):
        raise ValueError("expected exact reviewed commit")
    if (
        sha(Path(SITE).read_bytes()) != SITE_DIGEST
        or workflow.git(Path.cwd(), "rev-parse", "HEAD") != head
    ):
        raise ValueError("check out the exact reviewed #797 request")
    return workflow.git(Path.cwd(), "rev-parse", f"{head}^{{tree}}")

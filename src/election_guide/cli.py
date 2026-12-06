"""Command-line entry point for the election guide pipeline."""

import hashlib
import importlib
import json
import os
import re
import subprocess
import tempfile
from collections import Counter
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated, Any, cast
from zoneinfo import ZoneInfo

import typer
import yaml
from pydantic import ValidationError

from election_guide import __version__
from election_guide.analytics import (
    ARCHIVE_DIR,
    RETENTION_DAYS,
    TOKEN_VARIABLE,
    DailyRollup,
    archived_dates,
    missing_dates,
    newest_complete_day,
    open_analytics_zone,
    record_expired_gaps,
    window_floor,
    write_rollup,
)
from election_guide.authorities.registry import read_authority_registry
from election_guide.calendar import (
    ELECTION_TIMEZONE,
    EVIDENCE_MANIFEST_DIR,
    REFRESH_EVENT_DIR,
    RESULTS_DIR,
    due_milestones,
    election_date,
    missing_artifacts,
    plan_escalations,
    plan_issues,
    read_election_calendar,
    read_repository_artifacts,
    tracked_issue_numbers,
    unmarked_collisions,
    untracked_milestones,
)
from election_guide.calendar.github_tracker import GitHubIssueTracker
from election_guide.collection import read_adapter_spec, refresh_source, validate_adapter
from election_guide.collection.http import fetch_http
from election_guide.collection.refresh import RefreshOrderError, record_refresh_failure
from election_guide.collection.verification_cli import app as verification_app
from election_guide.evidence.manual import (
    import_manual_draft,
    read_manual_draft,
    validate_manual_draft,
)
from election_guide.evidence.models import (
    CapturedManifest,
    CaptureRequest,
    UnavailableManifest,
    UnavailableRequest,
)
from election_guide.evidence.storage import (
    read_capture_bytes,
    read_capture_manifest,
    record_capture,
    record_unavailable,
    survey_byte_presence,
    verify_capture,
)
from election_guide.hosting import (
    bundle_hash,
    published_release_tags,
    read_site_manifest,
    stage_pages_site,
    verify_declared_releases_published,
    verify_staged_pages_site,
)
from election_guide.hosting.production_check import render_summary_lines
from election_guide.hosting.production_probe import run_production_check
from election_guide.hosting.production_wait import wait_for_production
from election_guide.hosting.updates import (
    build_updates_snapshot,
    check_updates,
    compare_updates_snapshots,
)
from election_guide.hosting.updates_baseline import resolve_production_snapshot
from election_guide.initialization import initialize_election, read_election_configuration
from election_guide.inventory.importer import (
    extract_public_inputs,
    import_inventory,
    read_inventory,
    write_inventory,
)
from election_guide.inventory.initialized import (
    import_initialized_inventory,
    write_initialized_inventory,
)
from election_guide.normalization.matching import normalize_claim
from election_guide.normalization.models import (
    CanonicalDataset,
    ExtractedClaim,
    NormalizedEndorsement,
    OverrideRecord,
    ReviewDecision,
    ReviewItem,
    equal_allocation,
)
from election_guide.normalization.records import (
    list_records,
    list_review_decisions,
    list_review_items,
    new_override,
    new_review_decision,
    read_record,
    unresolved_review_items,
    write_record,
    write_review_decision,
    write_review_item,
)
from election_guide.publication import build_publication_bundle, write_publication_bundle
from election_guide.publication.lens_parity import (
    FIXTURE_COMMIT,
    FIXTURE_COMPUTED_AT,
    LENS_PARITY_SELECTIONS,
    build_parity_fixture,
)
from election_guide.release import (
    build_release,
    compare_release_bundles,
    compile_release_dataset,
    verify_release_compilation,
    verify_release_lineage,
)
from election_guide.release.automation_cli import app as release_automation_app
from election_guide.rendering import build_rendered_guide
from election_guide.results.ingest import (
    ResultsIngestError,
    build_election_results,
    merge_race_results,
)
from election_guide.results.ingest_secretary_of_state import build_sos_race_results
from election_guide.results.loader import (
    read_results,
    reject_committed_counting_status,
)
from election_guide.results.models import (
    ElectionResults,
    PreliminaryElectionResults,
    PreliminaryRefreshFailure,
    ResultsCapture,
)
from election_guide.results.preliminary import PreliminaryAdmissionPlan, build_preliminary_results
from election_guide.results.validation import validate_results_evidence, validate_results_inventory
from election_guide.scoring import (
    ConsensusReport,
    PublicationBlockedError,
    compare_consensus_snapshots,
    read_scoring_configuration,
    score_dataset,
    summarize_consensus_payload,
)
from election_guide.serialization import canonical_json_bytes, read_json, read_yaml
from election_guide.serialization import write_generated_bytes as _write_generated_bytes
from election_guide.sources.catalog import (
    PanelSnapshotCatalog,
    appended_panel_snapshot,
    read_panel_snapshot_catalog,
)
from election_guide.sources.link_check import run_link_check
from election_guide.sources.link_check_state import read_link_check_state, write_link_check_state
from election_guide.sources.link_rot_alert import (
    LinkRotAlertTracker,
    confirmed_failures,
    next_state,
)
from election_guide.sources.link_rot_alert import (
    reconcile_alert as reconcile_link_rot_alert,
)
from election_guide.sources.panel import build_panel_snapshot
from election_guide.sources.registry import read_source_registry, validate_registry_inventory
from election_guide.sources.report import render_discovery_report

app = typer.Typer(
    help="Build and audit the Seattle election endorsement consensus guide.",
    no_args_is_help=True,
)
inventory_app = typer.Typer(help="Import and validate the official Seattle ballot inventory.")
calendar_app = typer.Typer(help="Validate the declared election operations calendar.")
election_app = typer.Typer(help="Initialize and validate configuration for an election.")
sources_app = typer.Typer(help="Inspect and validate the frozen endorsement-source panel.")
evidence_app = typer.Typer(help="Capture, verify, and manually transcribe source evidence.")
manual_app = typer.Typer(help="Validate and import structured manual transcriptions.")
normalize_app = typer.Typer(help="Match and validate canonical endorsement records.")
review_app = typer.Typer(help="Inspect and resolve ambiguous normalization records.")
export_app = typer.Typer(help="Generate canonical machine-readable publication artifacts.")
render_app = typer.Typer(help="Render and validate the responsive HTML guide.")
release_app = typer.Typer(help="Compile, audit, and package a versioned public release.")
collect_app = typer.Typer(help="Refresh source-specific endorsement adapters.")
hosting_app = typer.Typer(help="Stage validated release artifacts for static hosting.")
results_app = typer.Typer(help="Validate committed post-election results against the inventory.")
analytics_app = typer.Typer(help="Archive zone analytics before Cloudflare's window drops them.")
app.add_typer(inventory_app, name="inventory")
app.add_typer(calendar_app, name="calendar")
app.add_typer(election_app, name="election")
app.add_typer(sources_app, name="sources")
app.add_typer(evidence_app, name="evidence")
app.add_typer(normalize_app, name="normalize")
app.add_typer(review_app, name="review")
app.add_typer(export_app, name="export")
app.add_typer(render_app, name="render")
app.add_typer(release_app, name="release")
release_app.add_typer(release_automation_app, name="automation")
app.add_typer(collect_app, name="collect")
app.add_typer(verification_app, name="verification")
app.add_typer(hosting_app, name="hosting")
app.add_typer(results_app, name="results")
app.add_typer(analytics_app, name="analytics")
evidence_app.add_typer(manual_app, name="manual")


@hosting_app.command("stage")
def hosting_stage(
    site_manifest: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    bundles: Annotated[
        list[str],
        typer.Option(
            "--bundle",
            help="Resolve one manifest bundle ID as BUNDLE_ID=PATH. Repeat for every election.",
        ),
    ],
    output_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("dist/cloudflare-site"),
    expected_git_commit: Annotated[
        str | None,
        typer.Option(help="Reject a current-election release not built from this Git revision."),
    ] = None,
    released_bundle_dir: Annotated[
        Path | None,
        typer.Option(
            file_okay=False,
            help=(
                "Resolve every declared bundle not passed with --bundle from its published "
                "GitHub Release, downloading and unpacking it here."
            ),
        ),
    ] = None,
) -> None:
    """Verify and atomically compose the complete public election archive."""
    try:
        bundle_dirs: dict[str, Path] = {}
        for assignment in bundles:
            bundle_id, separator, path = assignment.partition("=")
            if not separator or not bundle_id or not path:
                raise ValueError("bundle assignments must use BUNDLE_ID=PATH")
            if bundle_id in bundle_dirs:
                raise ValueError(f"bundle assignment repeats ID {bundle_id!r}")
            bundle_dirs[bundle_id] = Path(path)
        result = stage_pages_site(
            site_manifest,
            bundle_dirs,
            output_dir,
            expected_current_git_commit=expected_git_commit,
            released_bundle_dir=released_bundle_dir,
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError) as error:
        typer.echo(f"hosting stage failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"Pages site: {result.output_dir} "
        f"({len(result.election_paths)} elections; current {result.current_election_id} "
        f"{result.release_version})"
    )


@hosting_app.command("verify")
def hosting_verify(
    site_manifest: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    site_dir: Annotated[Path, typer.Argument(exists=True, file_okay=False, readable=True)],
    expected_git_commit: Annotated[
        str | None,
        typer.Option(help="Reject a current-election release not built from this Git revision."),
    ] = None,
) -> None:
    """Verify a completed Pages artifact against its deployment manifest."""
    try:
        result = verify_staged_pages_site(
            site_dir,
            site_manifest,
            expected_current_git_commit=expected_git_commit,
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError) as error:
        typer.echo(f"hosting verify failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"Pages site: verified ({len(result.elections)} elections; "
        f"current {result.current_election_id}; {len(result.assets)} assets)"
    )


@hosting_app.command("check-updates")
def hosting_check_updates(
    site_dir: Annotated[Path, typer.Argument(exists=True, file_okay=False, readable=True)],
    baseline_site_dir: Annotated[
        Path | None,
        typer.Option(
            help="Use a retained production artifact for an offline diagnostic comparison."
        ),
    ] = None,
    output_path: Annotated[Path, typer.Option(file_okay=True, dir_okay=False)] = Path(
        "dist/updates-check.json"
    ),
) -> None:
    """Require new served Updates entries for changes since successful production."""
    report: dict[str, Any]
    try:
        if baseline_site_dir is not None:
            report = check_updates(baseline_site_dir, site_dir)
            report["baseline"] = {"local_site_dir": str(baseline_site_dir)}
        else:
            with tempfile.TemporaryDirectory(prefix="updates-baseline-") as temporary:
                baseline, receipt = resolve_production_snapshot(Path(temporary) / "site")
                report = compare_updates_snapshots(baseline, build_updates_snapshot(site_dir))
                report["baseline"] = receipt
        report["candidate_manifest_sha256"] = hashlib.sha256(
            (site_dir / "deployment-manifest.json").read_bytes()
        ).hexdigest()
    except (
        OSError,
        UnicodeError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as error:
        report = {"schema_version": "1.0", "result": "fail", "error": str(error)}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(canonical_json_bytes(report))
    if report["result"] != "pass":
        typer.echo("Updates check failed", err=True)
        if "error" in report:
            typer.echo(report["error"], err=True)
        for election, result in report.get("elections", {}).items():
            if result["result"] != "pass":
                typer.echo(f"{election}: add a new entry to {result['updates_path']}", err=True)
                for page in result["changed_pages"]:
                    typer.echo(f"  {page}", err=True)
        raise typer.Exit(code=1)
    typer.echo(f"Updates: verified ({len(report['elections'])} elections; {output_path})")


@hosting_app.command("bundle-hash")
def hosting_bundle_hash(
    bundle_dir: Annotated[Path, typer.Argument(exists=True, file_okay=False, readable=True)],
) -> None:
    """Print the `bundle_sha256` a historical election must declare for this bundle."""
    try:
        if not (bundle_dir / "release-status.json").is_file():
            raise ValueError(
                f"{bundle_dir} has no release-status.json; it does not look like a release bundle"
            )
        digest = bundle_hash(bundle_dir)
    except (OSError, ValueError) as error:
        typer.echo(f"hosting bundle-hash failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    # Bare digest on stdout: the value exists to be pasted into `site.yaml` or
    # captured in a shell substitution, so nothing else is printed to standard
    # output. Reads the tree and writes nothing.
    typer.echo(digest)


@hosting_app.command("verify-releases")
def hosting_verify_releases(
    site_manifest: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    candidate_bundle_ids: Annotated[
        list[str] | None,
        typer.Option(
            "--candidate-bundle-id",
            help=(
                "Prepublication only: allow this exact manifest-declared current bundle to lack "
                "a published GitHub Release. Pass at most once; deployment must omit this option."
            ),
        ),
    ] = None,
) -> None:
    """Verify declared releases, with an explicit current-candidate prepublication mode."""
    try:
        candidates = candidate_bundle_ids or []
        if len(candidates) > 1:
            raise ValueError("prepublication verification accepts exactly one candidate bundle ID")
        manifest = read_site_manifest(site_manifest)
        verify_declared_releases_published(
            manifest,
            published_release_tags(),
            candidates[0] if candidates else None,
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError) as error:
        typer.echo(f"hosting verify-releases failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    detail = "; 1 current candidate unpublished" if candidates else ""
    typer.echo(f"Declared releases: verified ({len(manifest.elections)} declared{detail})")


@hosting_app.command("check-production")
def hosting_check_production(
    base_url: Annotated[
        str, typer.Argument(help="Canonical production origin, e.g. https://seattleelections.guide")
    ],
    expected_git_commit: Annotated[
        str | None, typer.Option(help="The full deployed commit production must match.")
    ] = None,
    availability_only: Annotated[
        bool,
        typer.Option(help="Check the served manifest and routes without release expectations."),
    ] = False,
    wait: Annotated[
        bool, typer.Option("--wait", help="Require two strict passes within 120 seconds.")
    ] = False,
    timeout: Annotated[float, typer.Option(help="Per-request timeout, in seconds.")] = 15.0,
    site_manifest_path: Annotated[
        Path,
        typer.Option(
            "--site-manifest",
            exists=True,
            dir_okay=False,
            readable=True,
            help="Trusted site declaration for production route and release expectations.",
        ),
    ] = Path("config/hosting/site.yaml"),
    calendar_path: Annotated[
        Path,
        typer.Option(
            "--calendar",
            exists=True,
            dir_okay=False,
            readable=True,
            help="Election calendar that defines the active stale-data window.",
        ),
    ] = Path("config/calendar/elections.yaml"),
    output_path: Annotated[
        Path | None,
        typer.Option(
            "--output",
            dir_okay=False,
            help="Write deterministic JSON evidence suitable for the release issue.",
        ),
    ] = None,
) -> None:
    """Read-only availability or explicit-release verification with optional JSON evidence."""
    checked_at = datetime.now(UTC)
    active_window = False
    try:
        site_manifest = read_site_manifest(site_manifest_path)
        if base_url.rstrip("/") != site_manifest.canonical_origin:
            raise ValueError(
                "base URL must equal site manifest canonical origin: "
                f"expected {site_manifest.canonical_origin}, found {base_url}"
            )
        if availability_only:
            if wait:
                raise ValueError("--wait requires strict release verification")
            if expected_git_commit is not None:
                raise ValueError("--availability-only cannot accept an expected Git commit")
        else:
            if expected_git_commit is None:
                raise ValueError("release verification requires --expected-git-commit")
            if re.fullmatch(r"[0-9a-f]{40}", expected_git_commit) is None:
                raise ValueError("expected Git commit must be a full 40-character lowercase SHA")
            calendar = read_election_calendar(calendar_path)
            due = due_milestones(calendar, as_of=checked_at.date(), lead_days=7)
            active_window = any(milestone.kind == "election_day" for milestone, _ in due)
    except (OSError, UnicodeError, ValidationError, ValueError) as error:
        typer.echo(f"hosting check-production failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    if wait:
        assert expected_git_commit is not None
        try:
            report = wait_for_production(
                base_url,
                expected_git_commit=expected_git_commit,
                site_manifest=site_manifest,
                active_window=active_window,
                timeout=timeout,
            )
        except ValueError as error:
            typer.echo(f"hosting check-production failed: {error}", err=True)
            raise typer.Exit(code=1) from error
        reports = report.attempts
    else:
        report = run_production_check(
            base_url,
            expected_git_commit=expected_git_commit,
            timeout=timeout,
            active_window=active_window,
            checked_at=checked_at,
            site_manifest=None if availability_only else site_manifest,
        )
        reports = (report,)
    if output_path is not None:
        try:
            _write_generated_json(output_path, report.model_dump(mode="json"))
        except OSError as error:
            typer.echo(f"hosting check-production failed: {error}", err=True)
            raise typer.Exit(code=1) from error
    for attempt in reports:
        for line in render_summary_lines(attempt):
            typer.echo(line)
    if wait and not report.ok:
        typer.echo("FAIL production confirmation deadline exceeded")
    if not report.ok:
        raise typer.Exit(code=1)


@calendar_app.command("validate")
def calendar_validate(
    calendar_path: Annotated[
        Path,
        typer.Argument(exists=True, dir_okay=False, readable=True),
    ] = Path("config/calendar/elections.yaml"),
) -> None:
    """Validate declared elections, milestone identity, and milestone offsets."""
    try:
        calendar = read_election_calendar(calendar_path)
    except ValueError as error:
        typer.echo(f"election calendar invalid: {error}", err=True)
        raise typer.Exit(code=1) from error
    scheduled = sorted(calendar.scheduled_date(milestone) for milestone in calendar.milestones)
    typer.echo(
        f"election calendar: valid ({len(calendar.elections)} elections, "
        f"{len(calendar.milestones)} milestones; {scheduled[0]} through {scheduled[-1]})"
    )


@calendar_app.command("track")
def calendar_track(
    calendar_path: Annotated[
        Path,
        typer.Argument(exists=True, dir_okay=False, readable=True),
    ] = Path("config/calendar/elections.yaml"),
    repository: Annotated[
        str, typer.Option(help="GitHub repository as OWNER/NAME.")
    ] = "shaug/seattle-election-guide",
    as_of: Annotated[
        str | None, typer.Option(help="Evaluate the window from this ISO 8601 date.")
    ] = None,
    lead_days: Annotated[
        int, typer.Option(help="Open issues for milestones due within this many days.")
    ] = 21,
    dry_run: Annotated[
        bool, typer.Option(help="Print what would be created without opening anything.")
    ] = False,
) -> None:
    """Open one tracking issue per calendar milestone coming due."""
    try:
        calendar = read_election_calendar(calendar_path)
        today = date.fromisoformat(as_of) if as_of is not None else datetime.now(UTC).date()
        tracker = GitHubIssueTracker(repository)
        # A dry run still reads existing state. Printing milestones that
        # already have issues would report work the real run would skip.
        tracked = tracker.read_tracked_issues()
        planned = plan_issues(
            calendar,
            as_of=today,
            lead_days=lead_days,
            existing_markers=set(tracked.markers),
        )
        # A milestone reaching the plan means no marker was read for it. If a
        # title says otherwise the two disagree, and opening another issue
        # would repeat that every run — so skip it and end loudly instead.
        collisions = unmarked_collisions(planned, tracked.titles)
        contradicted = {request.marker for request, _ in collisions}
        for request in planned:
            if request.marker in contradicted:
                continue
            if dry_run:
                typer.echo(f"would create: {request.title} [{request.marker}]")
            else:
                typer.echo(f"created: {tracker.create(request)}")
    except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError) as error:
        typer.echo(f"calendar tracking failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    verb = "would be opened" if dry_run else "opened"
    typer.echo(
        f"calendar tracking: {len(planned) - len(collisions)} {verb}, "
        f"window {lead_days} days from {today}"
    )
    for request, title in collisions:
        typer.echo(
            f"calendar tracking: skipped {request.marker!r} — an issue titled {title!r} "
            "already claims that milestone but carries no readable marker; an edit may have "
            "moved it off the body's last line",
            err=True,
        )
    if collisions:
        raise typer.Exit(code=1)


@calendar_app.command("watch")
def calendar_watch(
    calendar_path: Annotated[
        Path,
        typer.Argument(exists=True, dir_okay=False, readable=True),
    ] = Path("config/calendar/elections.yaml"),
    repository: Annotated[
        str, typer.Option(help="GitHub repository as OWNER/NAME.")
    ] = "shaug/seattle-election-guide",
    as_of: Annotated[
        str | None, typer.Option(help="Evaluate the windows from this ISO 8601 date.")
    ] = None,
    manifest_dir: Annotated[
        Path, typer.Option(file_okay=False, help="Evidence manifests a results capture writes.")
    ] = EVIDENCE_MANIFEST_DIR,
    refresh_dir: Annotated[
        Path, typer.Option(file_okay=False, help="Refresh events a collection refresh writes.")
    ] = REFRESH_EVENT_DIR,
    results_dir: Annotated[
        Path, typer.Option(file_okay=False, help="Published certified or amended results files.")
    ] = RESULTS_DIR,
    authority_registry_path: Annotated[
        Path,
        typer.Option(
            exists=True,
            dir_okay=False,
            readable=True,
            help="Counting authorities, which is what tells a results capture from a sweep's.",
        ),
    ] = Path("config/authorities/default.yaml"),
    dry_run: Annotated[
        bool, typer.Option(help="Print what would be escalated without posting anything.")
    ] = False,
) -> None:
    """Escalate milestones whose promised artifact never appeared."""
    try:
        calendar = read_election_calendar(calendar_path)
        # The election's own calendar, not UTC: artifact timestamps are
        # compared in Pacific, so the day count has to be too
        # (`election_date`).
        today = date.fromisoformat(as_of) if as_of is not None else election_date(datetime.now(UTC))
        artifacts = read_repository_artifacts(
            manifest_dir=manifest_dir,
            refresh_dir=refresh_dir,
            results_dir=results_dir,
            authority_ids=frozenset(
                read_authority_registry(authority_registry_path).authority_ids()
            ),
        )
        missing = missing_artifacts(calendar, as_of=today, artifacts=artifacts)
        tracker = GitHubIssueTracker(repository)
        # A dry run still reads existing state, exactly as tracking's does:
        # printing escalations a real run would skip reports work that is not
        # there to do.
        issue_numbers = tracker.read_tracked_issues().issue_numbers
        escalated = {
            number: tracker.read_escalation_markers(number)
            for item in missing
            for number in tracked_issue_numbers(item, issue_numbers)
        }
        planned = plan_escalations(
            missing, as_of=today, issue_numbers=issue_numbers, escalated=escalated
        )
        for request in planned:
            if dry_run:
                typer.echo(
                    f"would escalate: {request.milestone} [{request.stage}] "
                    f"on #{request.issue_number}"
                )
            else:
                tracker.escalate(request)
                typer.echo(
                    f"escalated: {request.milestone} [{request.stage}] on #{request.issue_number}"
                )
    except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError) as error:
        typer.echo(f"calendar watch failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    verb = "would be posted" if dry_run else "posted"
    typer.echo(
        f"calendar watch: {len(planned)} {verb}, {len(missing)} milestone(s) missing an "
        f"artifact, as of {today}"
    )
    # Nothing here opens the issue: `calendar track` owns creation and refuses a
    # milestone whose date has passed, so a missing one is reported rather than
    # invented.
    for item in untracked_milestones(missing, issue_numbers=issue_numbers):
        typer.echo(
            f"calendar watch: {item.milestone.election_id}/{item.milestone.id} is missing "
            f"{item.expectation.describe()} and has no tracking issue to escalate",
            err=True,
        )


@calendar_app.command("in-window")
def calendar_in_window(
    calendar_path: Annotated[
        Path,
        typer.Argument(exists=True, dir_okay=False, readable=True),
    ] = Path("config/calendar/elections.yaml"),
    kind: Annotated[
        str, typer.Option(help="Milestone kind that defines the window, e.g. election_day.")
    ] = "election_day",
    before_days: Annotated[
        int, typer.Option(help="Days before the milestone that count as inside the window.")
    ] = 7,
    as_of: Annotated[
        str | None, typer.Option(help="Evaluate the window from this ISO 8601 date.")
    ] = None,
) -> None:
    """Exit 0 when a KIND milestone falls within BEFORE_DAYS of AS_OF, else 1.

    Reuses the due-milestone window calendar tracking already defines, so
    election timing has exactly one source of truth (D5).
    """
    try:
        calendar = read_election_calendar(calendar_path)
        today = date.fromisoformat(as_of) if as_of is not None else datetime.now(UTC).date()
        due = due_milestones(calendar, as_of=today, lead_days=before_days)
    except ValueError as error:
        typer.echo(f"calendar in-window failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    in_window = any(milestone.kind == kind for milestone, _ in due)
    typer.echo("true" if in_window else "false")
    if not in_window:
        raise typer.Exit(code=1)


@election_app.command("init")
def election_init(
    seed_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    output_path: Annotated[Path, typer.Option("--output", dir_okay=False)],
) -> None:
    """Create deterministic election configuration from an offline seed."""
    try:
        configuration, created = initialize_election(seed_path, output_path)
    except (OSError, ValueError) as error:
        typer.echo(f"election initialization failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    status = "created" if created else "unchanged"
    typer.echo(
        f"election configuration: {status} ({configuration.election.id}; "
        f"{len(configuration.jurisdictions)} jurisdictions, "
        f"{len(configuration.races)} declared races) -> {output_path}"
    )


@election_app.command("validate")
def election_validate(
    configuration_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
) -> None:
    """Validate an initialized election configuration."""
    try:
        configuration = read_election_configuration(configuration_path)
    except ValueError as error:
        typer.echo(f"election configuration invalid: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"election configuration: valid ({configuration.election.id}; "
        f"source panel {configuration.source_panel.id}@{configuration.source_panel.version}; "
        f"scoring {configuration.scoring_policy.id}@{configuration.scoring_policy.version})"
    )


@collect_app.command("refresh")
def collect_refresh(
    adapter_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    checked_at: Annotated[str, typer.Option(help="Deterministic ISO 8601 refresh time.")],
    input_path: Annotated[
        Path | None,
        typer.Option(exists=True, dir_okay=False, readable=True, help="Offline artifact."),
    ] = None,
    live: Annotated[
        bool, typer.Option(help="Fetch the registered public URL; never enabled implicitly.")
    ] = False,
    media_type: Annotated[str | None, typer.Option(help="Required for offline artifacts.")] = None,
    title: Annotated[str | None, typer.Option()] = None,
    ocr_text_path: Annotated[
        Path | None, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = None,
    ocr_confidence: Annotated[str | None, typer.Option()] = None,
    inventory_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("data/normalized/wa-2026-primary-inventory.json"),
    registry_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "config/sources/default.yaml"
    ),
    storage_root: Annotated[Path, typer.Option(file_okay=False)] = Path("data/snapshots"),
    manifest_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/manifests/evidence"),
    extraction_dir: Annotated[Path, typer.Option(file_okay=False)] = Path(
        "data/collection/extractions"
    ),
    refresh_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/collection/refreshes"),
) -> None:
    """Create an immutable capture and semantic diff, or record an explicit failure."""
    timestamp: datetime | None = None
    spec = None
    try:
        if live == (input_path is not None):
            raise ValueError("choose exactly one of --live or --input-path")
        timestamp = _parse_aware_datetime(checked_at)
        spec = read_adapter_spec(adapter_path)
        inventory = read_inventory(inventory_path)
        registry = read_source_registry(registry_path)
        validate_registry_inventory(registry, inventory)
        validate_adapter(spec, inventory, registry)
        source = next(item for item in registry.sources if item.id == spec.source_id)
        if live and spec.adapter_kind == "dynamic_html":
            raise ValueError(
                "dynamic HTML live refresh requires a reviewed final-DOM artifact via --input-path"
            )

        temporary_path: Path | None = None
        if live:
            artifact = fetch_http(source.discovery.requested_url)
            with tempfile.NamedTemporaryFile(prefix="election-guide-", delete=False) as temporary:
                temporary.write(artifact.content)
                temporary.flush()
            temporary_path = Path(temporary.name)
            selected_path = temporary_path
            selected_media_type = artifact.media_type
            canonical_url = artifact.canonical_url
            redirect_chain = artifact.redirect_chain
            http_status = artifact.status
        else:
            if input_path is None or media_type is None:
                raise ValueError("offline refresh requires --input-path and --media-type")
            selected_path = input_path
            selected_media_type = media_type
            canonical_url = source.discovery.canonical_url or source.discovery.requested_url
            redirect_chain = []
            http_status = None

        try:
            request = CaptureRequest.model_validate(
                {
                    "source_id": spec.source_id,
                    "requested_url": (source.discovery.requested_url if live else canonical_url),
                    "canonical_url": canonical_url,
                    "redirect_chain": redirect_chain,
                    "retrieved_at": timestamp,
                    "http_status": http_status,
                    "media_type": selected_media_type,
                    "title": title or source.name,
                    "published_at": source.discovery.published_at,
                    "updated_at": source.discovery.updated_at,
                    "browser_required": spec.adapter_kind == "dynamic_html",
                    "redistribution": "restricted",
                    "redistribution_note": (
                        "Raw source retained locally for audit; not redistributed."
                    ),
                    "capture_method": {
                        "static_html": "static_html",
                        "dynamic_html": "browser",
                        "pdf": "pdf",
                        "image": "image",
                    }[spec.adapter_kind]
                    if live
                    else "manual_upload",
                }
            )
            event = refresh_source(
                spec,
                request,
                selected_path,
                storage_root=storage_root,
                manifest_dir=manifest_dir,
                extraction_dir=extraction_dir,
                refresh_dir=refresh_dir,
                ocr_text=(
                    ocr_text_path.read_text(encoding="utf-8") if ocr_text_path is not None else None
                ),
                ocr_confidence=ocr_confidence,
            )
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
    except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError) as error:
        if isinstance(error, RefreshOrderError):
            typer.echo(f"source refresh failed: {error}", err=True)
        elif spec is not None and timestamp is not None:
            try:
                event = record_refresh_failure(
                    spec.source_id,
                    timestamp,
                    str(error),
                    refresh_dir,
                    extraction_dir=extraction_dir,
                )
            except RefreshOrderError as order_error:
                typer.echo(
                    f"source refresh failed: {error}; failure event not appended: {order_error}",
                    err=True,
                )
            else:
                typer.echo(f"source refresh failed: {event.id}: {event.error}", err=True)
        else:
            typer.echo(f"source refresh failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"source refresh: {event.status} ({event.id}, {len(event.diff)} semantic changes)")
    if event.status == "failed":
        typer.echo(f"source refresh error: {event.error}", err=True)
        raise typer.Exit(code=1)


@release_app.command("compile")
def release_compile(
    ledger_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    inventory_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("data/normalized/wa-2026-primary-inventory.json"),
    registry_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "config/sources/default.yaml"
    ),
    output_path: Annotated[Path, typer.Option(dir_okay=False)] = Path(
        "data/normalized/canonical-dataset.json"
    ),
    snapshot_root: Annotated[Path, typer.Option(file_okay=False)] = Path(
        "data/releases/wa-2026-primary/snapshots"
    ),
    manifest_dir: Annotated[Path, typer.Option(file_okay=False)] = Path(
        "data/releases/wa-2026-primary/manifests"
    ),
) -> None:
    """Compile audited source decisions into permitted snapshots and canonical data."""
    try:
        dataset = compile_release_dataset(
            ledger_path,
            inventory_path,
            registry_path,
            output_path,
            snapshot_root,
            manifest_dir,
        )
    except (OSError, ValidationError, ValueError) as error:
        typer.echo(f"release compilation failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"release dataset: {output_path} "
        f"({len({capture.source_id for capture in dataset.captures})} sources, "
        f"{len(dataset.endorsements)} decisions)"
    )


@release_app.command("build")
def release_build(
    ledger_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    release_version: Annotated[str, typer.Option()],
    generated_at: Annotated[str, typer.Option(help="Deterministic ISO 8601 build timestamp.")],
    inventory_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("data/normalized/wa-2026-primary-inventory.json"),
    registry_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "config/sources/default.yaml"
    ),
    dataset_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "data/normalized/canonical-dataset.json"
    ),
    scoring_config_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("config/scoring/default.yaml"),
    rendering_config_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("config/rendering/guide.yaml"),
    snapshot_root: Annotated[Path, typer.Option(file_okay=False, readable=True)] = Path(
        "data/releases/wa-2026-primary/snapshots"
    ),
    manifest_dir: Annotated[Path, typer.Option(exists=True, file_okay=False, readable=True)] = Path(
        "data/releases/wa-2026-primary/manifests"
    ),
    output_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("dist/primary-release"),
    git_commit: Annotated[
        str | None, typer.Option(help="Code revision recorded in release manifests.")
    ] = None,
    chrome_path: Annotated[
        Path | None, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = None,
    results_dir: Annotated[
        Path,
        typer.Option(
            file_okay=False,
            help="Certified or amended post-election results, if any have been committed.",
        ),
    ] = Path("data/results"),
    calendar_path: Annotated[
        Path,
        typer.Option(
            exists=True,
            dir_okay=False,
            readable=True,
            help="Declared election operations calendar, for the certification milestone date.",
        ),
    ] = Path("config/calendar/elections.yaml"),
) -> None:
    """Run scoring, export, rendering, final audit, and deterministic packaging."""
    try:
        result = build_release(
            ledger_path=ledger_path,
            inventory_path=inventory_path,
            registry_path=registry_path,
            dataset_path=dataset_path,
            scoring_config_path=scoring_config_path,
            rendering_config_path=rendering_config_path,
            snapshot_root=snapshot_root,
            manifest_dir=manifest_dir,
            output_dir=output_dir,
            release_version=release_version,
            generated_at=_parse_aware_datetime(generated_at),
            git_commit=git_commit or _git_commit(),
            chrome_path=chrome_path,
            results_dir=results_dir,
            calendar_path=calendar_path,
        )
    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
        subprocess.SubprocessError,
        ValidationError,
        ValueError,
    ) as error:
        typer.echo(f"release build failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"release: {result.archive_path} "
        f"({result.status.displayed_endorsement_count} source decisions)"
    )


@release_app.command("verify")
def release_verify(
    ledger_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    inventory_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("data/normalized/wa-2026-primary-inventory.json"),
    registry_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "config/sources/default.yaml"
    ),
    dataset_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "data/normalized/canonical-dataset.json"
    ),
    snapshot_root: Annotated[
        Path, typer.Option(exists=True, file_okay=False, readable=True)
    ] = Path("data/releases/wa-2026-primary/snapshots"),
    manifest_dir: Annotated[Path, typer.Option(exists=True, file_okay=False, readable=True)] = Path(
        "data/releases/wa-2026-primary/manifests"
    ),
) -> None:
    """Recompile and byte-compare every tracked canonical release input."""
    try:
        dataset = verify_release_compilation(
            ledger_path,
            inventory_path,
            registry_path,
            dataset_path,
            snapshot_root,
            manifest_dir,
        )
    except (OSError, ValidationError, ValueError) as error:
        typer.echo(f"release verification failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"release inputs: reproducible "
        f"({len({capture.source_id for capture in dataset.captures})} sources, "
        f"{len(dataset.endorsements)} decisions)"
    )


@release_app.command("compare")
def release_compare(
    first_bundle: Annotated[Path, typer.Argument(exists=True, file_okay=False, readable=True)],
    second_bundle: Annotated[Path, typer.Argument(exists=True, file_okay=False, readable=True)],
) -> None:
    """Compare the deterministic artifact contract of two release bundles."""
    try:
        compare_release_bundles(first_bundle, second_bundle)
    except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError) as error:
        typer.echo(f"release comparison failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo("deterministic release artifacts match")


@release_app.command("verify-lineage")
def release_verify_lineage(
    published_bundle: Annotated[Path, typer.Argument(exists=True, readable=True)],
    production_bundle: Annotated[Path, typer.Argument(exists=True, readable=True)],
    release_candidate_sha: Annotated[str, typer.Argument()],
    production_candidate_sha: Annotated[str, typer.Argument()],
) -> None:
    """Verify release content across an intentional post-tag commit."""
    report = verify_release_lineage(
        published_bundle,
        production_bundle,
        release_candidate_sha,
        production_candidate_sha,
    )
    typer.echo(canonical_json_bytes(report.model_dump()).decode(), nl=False)
    if report.result != "pass":
        raise typer.Exit(code=1)


@app.command()
def version() -> None:
    """Print the installed package version."""
    typer.echo(__version__)


@app.command()
def doctor(
    project_root: Annotated[
        Path | None,
        typer.Option(
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            resolve_path=True,
            help="Repository root to inspect.",
        ),
    ] = None,
) -> None:
    """Check that the foundational project configuration exists."""
    root = (project_root or Path.cwd()).resolve()
    required_paths = (
        Path("PROJECT.md"),
        Path("DECISIONS.md"),
        Path("config/elections/wa-2026-primary.yaml"),
        Path("config/scoring/default.yaml"),
        Path("config/sources/default.yaml"),
    )
    missing = [path for path in required_paths if not (root / path).is_file()]
    if missing:
        for path in missing:
            typer.echo(f"missing: {path}", err=True)
        raise typer.Exit(code=1)
    typer.echo("foundation: ok")


@app.command("score")
def score(
    dataset_path: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, readable=True),
    ] = Path("data/normalized/canonical-dataset.json"),
    config: Annotated[
        str,
        typer.Option(help="Scoring configuration name or YAML path."),
    ] = "default",
    output_path: Annotated[
        Path,
        typer.Option(dir_okay=False),
    ] = Path("data/normalized/consensus.json"),
    computed_at: Annotated[
        str | None,
        typer.Option(help="Deterministic ISO 8601 build timestamp."),
    ] = None,
    allow_unresolved: Annotated[
        bool,
        typer.Option(help="Publish with a visible warning despite high-severity review work."),
    ] = False,
) -> None:
    """Compute exact consensus results from a canonical dataset."""
    try:
        timestamp = _score_timestamp(computed_at)
        configuration_path = (
            Path("config/scoring/default.yaml") if config == "default" else Path(config)
        )
        configuration = read_scoring_configuration(configuration_path)
        dataset = CanonicalDataset.model_validate(read_json(dataset_path))
        report = score_dataset(
            dataset,
            configuration,
            computed_at=timestamp,
            allow_unresolved=allow_unresolved,
        )
        _write_generated_json(output_path, report.model_dump(mode="json"))
    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
        ValidationError,
        PublicationBlockedError,
        ValueError,
    ) as error:
        typer.echo(f"scoring failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"consensus: {output_path} ({len(report.races)} races)")


@app.command("compare-scores")
def compare_scores(
    before_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    after_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    output_path: Annotated[
        Path,
        typer.Option(dir_okay=False),
    ] = Path("data/releases/wa-2026-primary/source-panel-impact.json"),
) -> None:
    """Write a deterministic source-panel scoring impact report."""
    try:
        before = summarize_consensus_payload(read_json(before_path))
        after = summarize_consensus_payload(read_json(after_path))
        report = compare_consensus_snapshots(before, after)
        _write_generated_json(output_path, report.model_dump(mode="json"))
    except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError) as error:
        typer.echo(f"score comparison failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"score impact: {output_path} ({len(report.changes)} changed races)")


@export_app.command("build")
def export_build(
    dataset_path: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, readable=True),
    ] = Path("data/normalized/canonical-dataset.json"),
    consensus_path: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, readable=True),
    ] = Path("data/normalized/consensus.json"),
    output_dir: Annotated[
        Path,
        typer.Option(file_okay=False),
    ] = Path("build"),
    snapshot_root: Annotated[
        Path,
        typer.Option(file_okay=False, readable=True),
    ] = Path("data/snapshots"),
    git_commit: Annotated[
        str | None,
        typer.Option(help="Code revision recorded in the build manifest."),
    ] = None,
) -> None:
    """Generate deterministic exports and the shared publication view model."""
    try:
        dataset = CanonicalDataset.model_validate(read_json(dataset_path))
        consensus = ConsensusReport.model_validate(
            read_json(consensus_path),
            context={"canonical_dataset": dataset},
        )
        bundle = build_publication_bundle(
            dataset,
            consensus,
            git_commit=git_commit or _git_commit(),
            snapshot_root=snapshot_root,
        )
        outputs = write_publication_bundle(bundle, output_dir)
    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
        subprocess.SubprocessError,
        ValidationError,
        ValueError,
    ) as error:
        typer.echo(f"publication export failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"publication exports: {output_dir} ({len(outputs)} artifacts)")


@export_app.command("lens-parity")
def export_lens_parity(
    dataset_path: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, readable=True),
    ] = Path("data/normalized/canonical-dataset.json"),
    scoring_config_path: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, readable=True),
    ] = Path("config/scoring/default.yaml"),
    snapshot_root: Annotated[
        Path,
        typer.Option(file_okay=False, readable=True),
    ] = Path("data/releases/wa-2026-primary/snapshots"),
    computed_at: Annotated[
        str,
        typer.Option(help="Scoring timestamp; must not predate the newest scoring input."),
    ] = FIXTURE_COMPUTED_AT,
    output: Annotated[Path, typer.Option(dir_okay=False)] = Path(
        "tests/js/fixtures/lens-parity.json"
    ),
) -> None:
    """Generate the client-lens parity fixture from the audited scoring engine."""
    try:
        timestamp = _score_timestamp(computed_at)
        dataset = CanonicalDataset.model_validate(read_json(dataset_path))
        configuration = read_scoring_configuration(scoring_config_path)
        consensus = score_dataset(
            dataset,
            configuration,
            computed_at=timestamp,
            allow_unresolved=True,
        )
        bundle = build_publication_bundle(
            dataset,
            consensus,
            git_commit=FIXTURE_COMMIT,
            snapshot_root=snapshot_root,
        )
        fixture = build_parity_fixture(
            dataset,
            configuration,
            bundle.view_model,
            LENS_PARITY_SELECTIONS,
            computed_at=timestamp,
        )
        _write_generated_json(output, fixture)
    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
        ValidationError,
        PublicationBlockedError,
        ValueError,
    ) as error:
        typer.echo(f"lens parity fixture failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"lens parity fixture: {output} "
        f"({len(LENS_PARITY_SELECTIONS)} selections x {len(consensus.races)} races)"
    )


@render_app.command("build")
def render_build(
    view_model_path: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, readable=True),
    ] = Path("build/publication_view_model.json"),
    config_path: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, readable=True),
    ] = Path("config/rendering/guide.yaml"),
    output_dir: Annotated[
        Path,
        typer.Option(file_okay=False),
    ] = Path("output/rendered"),
    chrome_path: Annotated[
        Path | None,
        typer.Option(exists=True, dir_okay=False, readable=True),
    ] = None,
) -> None:
    """Build the responsive HTML guide and its rendered visual checks."""
    try:
        rendered = build_rendered_guide(
            view_model_path,
            config_path,
            output_dir,
            chrome_path=chrome_path,
        )
    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
        subprocess.SubprocessError,
        ValidationError,
        ValueError,
    ) as error:
        typer.echo(f"guide rendering failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"rendered guide: {rendered.html_path} "
        f"({len(rendered.validation_report.checks)} checks passed)"
    )


@evidence_app.command("capture")
def evidence_capture(
    input_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    source_id: Annotated[str, typer.Option()],
    requested_url: Annotated[str, typer.Option()],
    canonical_url: Annotated[str, typer.Option()],
    retrieved_at: Annotated[str, typer.Option()],
    media_type: Annotated[str, typer.Option()],
    title: Annotated[str, typer.Option()],
    capture_method: Annotated[str, typer.Option()],
    redistribution: Annotated[str, typer.Option()],
    redistribution_note: Annotated[str, typer.Option()],
    compress: Annotated[
        bool, typer.Option("--gzip", help="Store permitted official evidence as lossless gzip.")
    ] = False,
    http_status: Annotated[int | None, typer.Option()] = None,
    redirect_url: Annotated[list[str] | None, typer.Option("--redirect-url")] = None,
    published_at: Annotated[str | None, typer.Option()] = None,
    updated_at: Annotated[str | None, typer.Option()] = None,
    browser_required: Annotated[bool, typer.Option()] = False,
    registry_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "config/sources/default.yaml"
    ),
    authority_registry_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("config/authorities/default.yaml"),
    storage_root: Annotated[Path, typer.Option(file_okay=False)] = Path("data/snapshots"),
    manifest_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/manifests/evidence"),
) -> None:
    """Ingest a local artifact into immutable content-addressed storage."""
    try:
        _require_registered_source(
            source_id, registry_path, authority_registry_path=authority_registry_path
        )
        request = CaptureRequest.model_validate(
            {
                "source_id": source_id,
                "requested_url": requested_url,
                "canonical_url": canonical_url,
                "redirect_chain": redirect_url or [],
                "retrieved_at": retrieved_at,
                "http_status": http_status,
                "media_type": media_type,
                "title": title,
                "published_at": published_at,
                "updated_at": updated_at,
                "capture_method": capture_method,
                "browser_required": browser_required,
                "redistribution": redistribution,
                "redistribution_note": redistribution_note,
            }
        )
        output = record_capture(
            request,
            input_path,
            storage_root,
            manifest_dir,
            compress=compress,
            authority_registry_path=authority_registry_path,
        )
    except (OSError, ValidationError, ValueError) as error:
        typer.echo(f"evidence capture failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"evidence capture: {output}")


@evidence_app.command("unavailable")
def evidence_unavailable(
    source_id: Annotated[str, typer.Option()],
    requested_url: Annotated[str, typer.Option()],
    retrieved_at: Annotated[str, typer.Option()],
    unavailable_reason: Annotated[str, typer.Option()],
    redistribution_note: Annotated[str, typer.Option()],
    canonical_url: Annotated[str | None, typer.Option()] = None,
    http_status: Annotated[int | None, typer.Option()] = None,
    media_type: Annotated[str | None, typer.Option()] = None,
    title: Annotated[str | None, typer.Option()] = None,
    redirect_url: Annotated[list[str] | None, typer.Option("--redirect-url")] = None,
    browser_required: Annotated[bool, typer.Option()] = False,
    registry_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "config/sources/default.yaml"
    ),
    authority_registry_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("config/authorities/default.yaml"),
    manifest_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/manifests/evidence"),
) -> None:
    """Record a source that could not be captured without bypassing access controls."""
    try:
        _require_registered_source(
            source_id, registry_path, authority_registry_path=authority_registry_path
        )
        request = UnavailableRequest.model_validate(
            {
                "source_id": source_id,
                "requested_url": requested_url,
                "canonical_url": canonical_url,
                "redirect_chain": redirect_url or [],
                "retrieved_at": retrieved_at,
                "http_status": http_status,
                "media_type": media_type,
                "title": title,
                "capture_method": "unavailable",
                "browser_required": browser_required,
                "redistribution": "restricted",
                "redistribution_note": redistribution_note,
                "unavailable_reason": unavailable_reason,
            }
        )
        output = record_unavailable(request, manifest_dir)
    except (OSError, ValidationError, ValueError) as error:
        typer.echo(f"unavailable evidence record failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"unavailable evidence: {output}")


@evidence_app.command("verify")
def evidence_verify(
    manifest_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    storage_root: Annotated[Path, typer.Option(file_okay=False)] = Path("data/snapshots"),
) -> None:
    """Verify captured evidence bytes against an immutable manifest."""
    try:
        manifest = read_capture_manifest(manifest_path)
        verify_capture(manifest, storage_root)
    except (OSError, ValueError) as error:
        typer.echo(f"evidence verification failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"evidence: valid ({manifest.id}, {manifest.availability})")


@evidence_app.command("retention-plan")
def evidence_retention_plan(
    inventory_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
) -> None:
    """Triage declared operational payloads; never delete or authorize deletion (#768)."""
    from election_guide.evidence.retention import RetentionInventory, retention_plan

    try:
        inventory = RetentionInventory.model_validate_json(inventory_path.read_text())
        plan = retention_plan(inventory)
    except (OSError, ValueError) as error:
        typer.echo(f"retention plan failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(plan.model_dump_json(indent=2))


@evidence_app.command("verify-all")
def evidence_verify_all(
    # `exists=True` matches `release verify`, the other read-only sweep: a
    # manifest directory that is not there must fail, not report a green zero
    # manifests, which is the same "reads as intact evidence" failure this
    # command exists to catch.
    manifest_dir: Annotated[Path, typer.Option(exists=True, file_okay=False, readable=True)] = Path(
        "data/manifests/evidence"
    ),
    storage_root: Annotated[Path, typer.Option(file_okay=False)] = Path("data/snapshots"),
    require_local: Annotated[
        bool,
        typer.Option(help="Also require restricted bytes, for a machine that should hold them."),
    ] = False,
) -> None:
    """Report every manifest's bytes as present or missing (issue #357).

    A manifest whose artifact nobody still holds is not intact evidence, and
    verifying one manifest at a time never revealed that. Fails on a lost or
    corrupt artifact; reports a restricted artifact whose store is absent from
    this environment as `expected-absent`, since CI can never hold those bytes
    (`docs/COLLECTION.md`).
    """
    try:
        survey = survey_byte_presence(
            manifest_dir,
            local_storage_root=storage_root,
            require_local=require_local,
        )
    except (OSError, ValueError) as error:
        typer.echo(f"evidence sweep failed: {error}", err=True)
        raise typer.Exit(code=1) from error

    for entry in survey:
        detail = f" — {entry.detail}" if entry.detail else ""
        typer.echo(f"{entry.status:<15} {entry.capture_id}{detail}")

    counts = Counter(entry.status for entry in survey)
    summary = ", ".join(f"{count} {status}" for status, count in sorted(counts.items()))
    typer.echo(f"evidence: {len(survey)} manifests ({summary or 'none'})")
    if counts["missing"] or counts["corrupt"]:
        raise typer.Exit(code=1)


@manual_app.command("validate")
def manual_validate(
    draft_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    registry_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "config/sources/default.yaml"
    ),
    storage_root: Annotated[Path, typer.Option(file_okay=False)] = Path("data/snapshots"),
    manifest_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/manifests/evidence"),
) -> None:
    """Validate a manual transcription and its captured evidence reference."""
    try:
        draft = read_manual_draft(draft_path)
        _require_registered_source(draft.source_id, registry_path)
        entry = validate_manual_draft(draft, manifest_dir, storage_root)
    except (OSError, ValidationError, ValueError) as error:
        typer.echo(f"manual entry invalid: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"manual entry: valid ({entry.id}, {entry.review_status})")


@manual_app.command("import")
def manual_import(
    draft_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    registry_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "config/sources/default.yaml"
    ),
    storage_root: Annotated[Path, typer.Option(file_okay=False)] = Path("data/snapshots"),
    manifest_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/manifests/evidence"),
    output_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/review/manual"),
) -> None:
    """Import a validated manual transcription as immutable canonical JSON."""
    try:
        draft = read_manual_draft(draft_path)
        _require_registered_source(draft.source_id, registry_path)
        output = import_manual_draft(draft, manifest_dir, storage_root, output_dir)
    except (OSError, ValidationError, ValueError) as error:
        typer.echo(f"manual entry import failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"manual entry: {output}")


@sources_app.command("validate")
def sources_validate(
    registry_path: Annotated[
        Path,
        typer.Argument(exists=True, dir_okay=False, readable=True),
    ] = Path("config/sources/default.yaml"),
    inventory_path: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, readable=True),
    ] = Path("data/normalized/wa-2026-primary-inventory.json"),
) -> None:
    """Validate panel roles, discovery state, eligibility, and overlap metadata."""
    try:
        registry = read_source_registry(registry_path)
        inventory = read_inventory(inventory_path)
        validate_registry_inventory(registry, inventory)
    except ValueError as error:
        typer.echo(f"source registry invalid: {error}", err=True)
        raise typer.Exit(code=1) from error
    role_counts = {
        role: sum(source.panel_role == role for source in registry.sources)
        for role in ("consensus", "comparison", "excluded")
    }
    typer.echo(
        f"source registry: valid ({len(registry.sources)} proposed; "
        f"{role_counts['consensus']} consensus, {role_counts['comparison']} comparison, "
        f"{role_counts['excluded']} excluded)"
    )


@sources_app.command("snapshot")
def sources_snapshot(
    registry_path: Annotated[
        Path,
        typer.Argument(exists=True, dir_okay=False, readable=True),
    ] = Path("config/sources/default.yaml"),
    catalog_path: Annotated[Path, typer.Option(dir_okay=False)] = Path(
        "data/releases/wa-2026-primary/panel-snapshots.json"
    ),
) -> None:
    """Append the current panel snapshot to the append-only migration catalog."""
    try:
        registry = read_source_registry(registry_path)
        snapshot = build_panel_snapshot(registry)
        if catalog_path.exists():
            catalog = appended_panel_snapshot(read_panel_snapshot_catalog(catalog_path), snapshot)
        else:
            catalog = PanelSnapshotCatalog(election_id=registry.election_id, snapshots=[snapshot])
        _write_generated_json(catalog_path, catalog.model_dump(mode="json"))
    except (OSError, UnicodeError, ValidationError, ValueError) as error:
        typer.echo(f"panel snapshot failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"panel snapshots: {catalog_path} "
        f"({len(catalog.snapshots)} published; current {snapshot.panel_id})"
    )


@sources_app.command("report")
def sources_report(
    registry_path: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, readable=True),
    ] = Path("config/sources/default.yaml"),
    output: Annotated[Path, typer.Option(dir_okay=False)] = Path("docs/SOURCE_DISCOVERY.md"),
    inventory_path: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, readable=True),
    ] = Path("data/normalized/wa-2026-primary-inventory.json"),
) -> None:
    """Render the human-readable discovery report from the frozen registry."""
    try:
        registry = read_source_registry(registry_path)
        inventory = read_inventory(inventory_path)
        validate_registry_inventory(registry, inventory)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(render_discovery_report(registry), encoding="utf-8")
    except (OSError, ValueError) as error:
        typer.echo(f"source report failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"source report: {len(registry.sources)} proposed sources -> {output}")


@sources_app.command("check-links")
def sources_check_links(
    registry_path: Annotated[
        Path | None,
        typer.Argument(exists=True, dir_okay=False, readable=True),
    ] = None,
    site_manifest: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "config/hosting/site.yaml"
    ),
    calendar_path: Annotated[
        Path, typer.Option("--calendar", exists=True, dir_okay=False, readable=True)
    ] = Path("config/calendar/elections.yaml"),
    state_path: Annotated[
        Path,
        typer.Option(help="Where the previous run's failing URLs are read from and written to."),
    ] = Path(".cache/link-check-state.json"),
    repository: Annotated[
        str, typer.Option(help="GitHub repository as OWNER/NAME, for the alert issue.")
    ] = "shaug/seattle-election-guide",
    timeout: Annotated[float, typer.Option(help="Per-request timeout, in seconds.")] = 15.0,
    delay: Annotated[float, typer.Option(help="Pause between requests, in seconds.")] = 1.0,
    dry_run: Annotated[
        bool,
        typer.Option(
            help="Report the result without opening, updating, or closing an alert issue, "
            "or saving state."
        ),
    ] = False,
    github_output: Annotated[
        Path | None,
        typer.Option(
            dir_okay=False, help="Append state_written=true only after saving check state."
        ),
    ] = None,
) -> None:
    """Check current cited sources through election day; preserve history once voting closes."""
    try:
        current_election_id = None
        if registry_path is None:
            current_election_id = read_site_manifest(site_manifest).current_election_id
            # Keep the historical primary's registry name, as release inputs do.
            registry_name = (
                "default" if current_election_id == "wa-2026-primary" else current_election_id
            )
            registry_path = Path("config/sources") / f"{registry_name}.yaml"
        registry = read_source_registry(registry_path)
        if current_election_id is not None and registry.election_id != current_election_id:
            raise ValueError("source registry election does not match the site's current election")
        calendar = read_election_calendar(calendar_path)
        try:
            voting_day = calendar.election(registry.election_id).election_date
        except KeyError as error:
            raise ValueError(f"calendar declares no election {registry.election_id!r}") from error
        checked_at = datetime.now(UTC)
    except (OSError, UnicodeError, ValueError) as error:
        typer.echo(f"sources check-links failed: {error}", err=True)
        raise typer.Exit(code=1) from error

    if checked_at.astimezone(ZoneInfo(ELECTION_TIMEZONE)).date() > voting_day:
        typer.echo(
            f"sources check-links: skipped {registry.election_id}; voting closed after "
            f"{voting_day} ({ELECTION_TIMEZONE}); no link requests, alert or state changes"
        )
        return

    results = run_link_check(registry, timeout_seconds=timeout, delay_seconds=delay)
    previous = read_link_check_state(state_path)
    confirmed = confirmed_failures(results, previous)

    failing = [result for result in results if not result.ok]
    typer.echo(
        f"sources check-links: checked {len(results)} cited link(s), {len(failing)} unreachable "
        f"this run, {len(confirmed)} confirmed across consecutive runs"
    )
    for result in failing:
        typer.echo(f"FAIL {result.target.source_id} ({result.target.url}): {result.error}")

    if dry_run:
        typer.echo("sources check-links: dry run, no alert issue or state changes")
    else:
        write_link_check_state(state_path, next_state(results))
        if github_output is not None:
            with github_output.open("a", encoding="utf-8") as stream:
                stream.write("state_written=true\n")
        try:
            outcome = reconcile_link_rot_alert(
                LinkRotAlertTracker(repository),
                confirmed,
                checked_at=checked_at.isoformat(),
            )
        except ValueError as error:
            typer.echo(f"sources check-links failed: {error}", err=True)
            raise typer.Exit(code=1) from error
        typer.echo(f"sources check-links: {outcome}")
    if confirmed:
        raise typer.Exit(code=1)


@inventory_app.command("import")
def inventory_import(
    config: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)],
    candidates: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)],
    pco_democrats: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)],
    pco_republicans: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)],
    precinct_crosswalk: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)],
    output: Annotated[Path, typer.Option(dir_okay=False)] = Path(
        "data/normalized/wa-2026-primary-inventory.json"
    ),
) -> None:
    """Import captured King County files after verifying their hashes."""
    try:
        inventory = import_inventory(
            config,
            {
                "candidates": candidates,
                "pco_democrats": pco_democrats,
                "pco_republicans": pco_republicans,
                "precinct_crosswalk": precinct_crosswalk,
            },
        )
        write_inventory(inventory, output)
    except ValueError as error:
        typer.echo(f"inventory import failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"inventory: {len(inventory.races)} races, "
        f"{sum(len(race.choices) for race in inventory.races)} choices -> {output}"
    )


@inventory_app.command("import-initialized")
def inventory_import_initialized(
    configuration_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    manifest_path: Annotated[
        Path, typer.Option("--manifest", exists=True, dir_okay=False, readable=True)
    ],
    ballot_path: Annotated[
        Path, typer.Option("--ballot-choices", exists=True, dir_okay=False, readable=True)
    ],
    output: Annotated[Path, typer.Option(dir_okay=False)] = Path(
        "data/normalized/initialized-election-inventory.json"
    ),
) -> None:
    """Materialize initialized IDs from hash-verified canonical offline ballot rows."""
    try:
        inventory = import_initialized_inventory(
            configuration_path,
            manifest_path,
            ballot_path,
        )
        created = write_initialized_inventory(inventory, output)
    except (OSError, UnicodeError, ValueError) as error:
        typer.echo(f"initialized inventory import failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    status = "created" if created else "unchanged"
    typer.echo(
        f"initialized inventory: {status} ({len(inventory.races)} races, "
        f"{sum(len(race.choices) for race in inventory.races)} choices) -> {output}"
    )


@inventory_app.command("extract")
def inventory_extract(
    config: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)],
    candidates: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)],
    pco_democrats: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)],
    pco_republicans: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)],
    output_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/extracted/official"),
) -> None:
    """Write privacy-stripped extracts from hash-verified official CSVs."""
    try:
        outputs = extract_public_inputs(
            config,
            {
                "candidates": candidates,
                "pco_democrats": pco_democrats,
                "pco_republicans": pco_republicans,
            },
            output_dir,
        )
    except ValueError as error:
        typer.echo(f"inventory extract failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    for output in outputs:
        typer.echo(f"extracted: {output}")


@inventory_app.command("validate")
def inventory_validate(
    inventory_path: Annotated[
        Path,
        typer.Argument(exists=True, dir_okay=False, readable=True),
    ] = Path("data/normalized/wa-2026-primary-inventory.json"),
) -> None:
    """Validate canonical IDs, provenance, hierarchy, and race membership."""
    try:
        inventory = read_inventory(inventory_path)
    except ValueError as error:
        typer.echo(f"inventory invalid: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"inventory: valid ({len(inventory.races)} races, "
        f"{sum(len(race.choices) for race in inventory.races)} choices)"
    )


@results_app.command("validate")
def results_validate(
    results_path: Annotated[
        Path,
        typer.Argument(exists=True, dir_okay=False, readable=True),
    ],
    inventory_path: Annotated[
        Path | None, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = None,
) -> None:
    """Validate one committed results file: schema, inventory, and evidence.

    Committed results files are only ever `certified` or `amended`
    (docs/RESULTS.md, Data model) — a `counting`-status file fails here even
    though the schema itself allows it for forward compatibility.
    """
    try:
        results = read_results(results_path)
        reject_committed_counting_status(results)
        if inventory_path is None:
            # An election identity is never an arbitrary filesystem path.
            if results.election_id not in {"wa-2026-primary", "wa-2026-general"}:
                raise ValueError("provide --inventory-path for an undeclared election")
            inventory_path = Path("data/normalized") / f"{results.election_id}-inventory.json"
        inventory = read_inventory(inventory_path)
        validate_results_inventory(results, inventory)
        validate_results_evidence(results)
    except (OSError, ValidationError, ValueError) as error:
        typer.echo(f"results invalid: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"results: valid ({results.election_id}, {results.status}, {len(results.races)} races)"
    )


@results_app.command("acquire-preliminary")
def results_acquire_preliminary(
    source: Annotated[str, typer.Argument(help="Reviewed feed: county or statewide.")],
    repository_root: Annotated[Path, typer.Option(exists=True, file_okay=False)] = Path("."),
    compress: Annotated[
        bool, typer.Option("--gzip", help="Store the verified export as lossless gzip.")
    ] = False,
    live: Annotated[
        bool, typer.Option(help="Explicitly enable one live official request.")
    ] = False,
) -> None:
    """Capture one official export; never ingest counts or publish a release."""
    from election_guide.results.acquisition import acquire_preliminary

    if not live:
        typer.echo("preliminary acquisition requires explicit --live", err=True)
        raise typer.Exit(code=1)
    try:
        manifest = acquire_preliminary(source, repository_root=repository_root, compress=compress)
    except (OSError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"preliminary capture: {manifest}")


@results_app.command("ingest-preliminary")
def results_ingest_preliminary(
    mapping_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    inventory_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)],
    repository_root: Annotated[Path, typer.Option(exists=True, file_okay=False)] = Path("."),
    output_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/results"),
) -> None:
    """Admit a reviewed whole-jurisdiction mapping from retained official captures.

    Offline only. This neither obtains official bytes nor certifies data, and
    it never downgrades a certified file or substitutes capture time for count time.
    """
    try:
        plan = PreliminaryAdmissionPlan.model_validate(read_yaml(mapping_path))
        inventory = read_inventory(inventory_path)
        results = build_preliminary_results(plan, inventory, repository_root=repository_root)
        output_path = output_dir / f"{results.election_id}.yaml"
        if output_path.exists():
            previous = read_results(output_path)
            if not isinstance(previous, PreliminaryElectionResults):
                raise ValueError(
                    "cannot overwrite a legacy/certified results file with preliminary data"
                )
            from election_guide.results.refresh import merge_preliminary_history

            results = merge_preliminary_history(results, previous)
            validate_results_evidence(results, repository_root=repository_root)
        _write_generated_yaml(output_path, results.model_dump(mode="json"))
    except (OSError, ValidationError, ValueError) as error:
        typer.echo(f"preliminary ingest failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"preliminary results: {output_path} ({len(results.races)} whole-jurisdiction races)"
    )


@results_app.command("prepare-refresh")
def results_prepare_refresh(
    mapping_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    inventory_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)],
    repository_root: Annotated[Path, typer.Option(exists=True, file_okay=False)] = Path("."),
    live: Annotated[bool, typer.Option()] = False,
) -> None:
    """Prepare a full official snapshot once; do not publish or certify it."""
    from election_guide.results.refresh import prepare_preliminary_refresh

    if not live:
        typer.echo("preliminary refresh requires explicit --live", err=True)
        raise typer.Exit(code=1)
    try:
        report = prepare_preliminary_refresh(
            mapping_path, inventory_path, repository_root=repository_root
        )
    except (OSError, ValueError) as error:
        typer.echo(canonical_json_bytes({"status": "blocked", "reason": str(error)}).decode())
        raise typer.Exit(code=1) from error
    typer.echo(canonical_json_bytes(report).decode())


@results_app.command("plan-publication")
def results_plan_publication(
    previous_results: Annotated[Path, typer.Argument(exists=True, dir_okay=False)],
    checked_at: Annotated[str, typer.Option(help="Actual timezone-aware source check time.")],
    repository_root: Annotated[Path, typer.Option(exists=True, file_okay=False)] = Path("."),
) -> None:
    """Validate prepared counts and append only a necessary information Update."""
    from election_guide.results.publication import (
        append_preliminary_update,
        build_preliminary_update,
    )

    try:
        previous = read_results(previous_results)
        current = read_results(repository_root / "data/results/wa-2026-general.yaml")
        inventory = read_inventory(
            repository_root / "data/normalized/wa-2026-general-inventory.json"
        )
        validate_results_inventory(current, inventory)
        validate_results_evidence(current, repository_root=repository_root)
        original_hashes: dict[str, str] = {}
        for race in [*previous.races, *current.races]:
            manifest = read_capture_manifest(repository_root / race.capture_evidence)
            if not isinstance(manifest, CapturedManifest):
                raise ValueError("preliminary publication requires retained original bytes")
            original_hashes[race.capture_evidence] = manifest.content_sha256
        entry = build_preliminary_update(
            previous,
            current,
            checked_at=datetime.fromisoformat(checked_at),
            original_hashes=original_hashes,
        )
        appended = entry is not None and append_preliminary_update(
            repository_root / "data/corrections/wa-2026-general.yaml", entry
        )
    except (OSError, ValueError) as error:
        typer.echo(f"preliminary publication plan failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        canonical_json_bytes(
            {
                "status": "prepared",
                "information_update_added": appended,
                "publication": "normal review and release gates required",
            }
        ).decode()
    )


@results_app.command("record-refresh-failure")
def results_record_refresh_failure(
    results_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    failure_capture: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    repository_root: Annotated[Path, typer.Option(exists=True, file_okay=False)] = Path("."),
) -> None:
    """Append an actual access observation without changing counts or their clocks."""
    try:
        results = read_results(results_path)
        if not isinstance(results, PreliminaryElectionResults):
            raise ValueError("refresh failure metadata applies only to preliminary results")
        manifest = read_capture_manifest(failure_capture)
        if not isinstance(manifest, UnavailableManifest):
            raise ValueError("refresh failure requires an actual unavailable observation")
        reference = failure_capture.resolve().relative_to(repository_root.resolve()).as_posix()
        if any(item.evidence == reference for item in results.failed_refreshes):
            raise ValueError("refresh failure is already recorded")
        failure = PreliminaryRefreshFailure(
            authority_id=manifest.source_id,
            checked_at=manifest.retrieved_at,
            evidence=reference,
        )
        updated = PreliminaryElectionResults.model_validate(
            {
                **results.model_dump(),
                "failed_refreshes": [*results.failed_refreshes, failure],
            }
        )
        validate_results_evidence(updated, repository_root=repository_root)
        _write_generated_yaml(results_path, updated.model_dump(mode="json"))
    except (OSError, ValidationError, ValueError) as error:
        typer.echo(f"preliminary refresh record failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"preliminary refresh failure recorded: {results_path}")


@results_app.command("ingest")
def results_ingest(
    election_id: Annotated[str, typer.Option()],
    authority_id: Annotated[str, typer.Option(help="Id in the counting-authority registry.")],
    certified_on: Annotated[str, typer.Option(help="Certification date, ISO 8601 (YYYY-MM-DD).")],
    certified_capture: Annotated[
        Path,
        typer.Option(
            exists=True,
            dir_okay=False,
            readable=True,
            help="Evidence manifest for the captured certified CSV export.",
        ),
    ],
    election_night_capture: Annotated[
        Path | None,
        typer.Option(
            exists=True, dir_okay=False, readable=True, help="Optional evidence manifest."
        ),
    ] = None,
    race_id: Annotated[
        list[str] | None,
        typer.Option(
            "--race-id",
            help=(
                "Required. Restrict ingestion to exactly these publication-eligible race IDs; "
                "every one must be found in the export. Deliberately has no "
                "every-publication-eligible-race default: name exactly the races this capture "
                "can state the true total for, honoring the county-scope decision "
                "(docs/RESULTS.md) rather than silently publishing a partial county tally as "
                "final for a race whose district crosses a county line."
            ),
        ),
    ] = None,
    inventory_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("data/normalized/wa-2026-primary-inventory.json"),
    authority_registry_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("config/authorities/default.yaml"),
    calendar_path: Annotated[
        Path,
        typer.Option(
            exists=True,
            dir_okay=False,
            readable=True,
            help="Election calendar whose certification date must match --certified-on.",
        ),
    ] = Path("config/calendar/elections.yaml"),
    storage_root: Annotated[Path, typer.Option(file_okay=False)] = Path("data/snapshots"),
    output_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/results"),
) -> None:
    """Produce `data/results/<election-id>.yaml` from a captured certified export.

    Reads the certified CSV's bytes from already-captured, hash-verified
    evidence — the same evidence-capture and provenance discipline as
    endorsement collection (docs/COLLECTION.md) — rather than an arbitrary
    unverified file. Never fetches the network itself.
    """
    try:
        if not race_id:
            raise ValueError("results ingest requires at least one --race-id")
        inventory = read_inventory(inventory_path)
        if inventory.election.id != election_id:
            raise ValueError(f"inventory belongs to {inventory.election.id!r}, not {election_id!r}")
        certification_date = date.fromisoformat(certified_on)
        calendar_certification_date = read_election_calendar(calendar_path).certification_date(
            election_id
        )
        if (
            calendar_certification_date is not None
            and certification_date != calendar_certification_date
        ):
            raise ValueError(
                f"election {election_id!r}: --certified-on gives {certification_date}, "
                f"but calendar {calendar_path} gives certification {calendar_certification_date}"
            )
        authority_registry = read_authority_registry(authority_registry_path)
        authority = next(
            (item for item in authority_registry.authorities if item.id == authority_id), None
        )
        if authority is None:
            raise ValueError(f"unknown authority id {authority_id!r}")

        certified_manifest = _admit_captured_manifest(certified_capture, storage_root, "certified")
        csv_content = read_capture_bytes(certified_manifest, storage_root)

        captures = [
            ResultsCapture(
                kind="certified",
                captured_at=certified_manifest.retrieved_at,
                evidence=str(certified_capture),
            )
        ]
        if election_night_capture is not None:
            election_night_manifest = _admit_captured_manifest(
                election_night_capture, storage_root, "election-night"
            )
            captures.insert(
                0,
                ResultsCapture(
                    kind="election_night",
                    captured_at=election_night_manifest.retrieved_at,
                    evidence=str(election_night_capture),
                ),
            )

        results = build_election_results(
            csv_content,
            inventory,
            authority=authority.name,
            certified_on=certification_date,
            captures=captures,
            expected_race_ids=frozenset(race_id),
        )
        validate_results_inventory(results, inventory)
        validate_results_evidence(results)
        output_path = output_dir / f"{election_id}.yaml"
        _write_generated_yaml(output_path, results.model_dump(mode="json"))
    except (OSError, ValidationError, ValueError, ResultsIngestError) as error:
        typer.echo(f"results ingest failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"results: {output_path} ({results.election_id}, {results.status}, "
        f"{len(results.races)} races)"
    )


@results_app.command("ingest-secretary-of-state")
def results_ingest_secretary_of_state(
    election_id: Annotated[str, typer.Option()],
    authority_id: Annotated[str, typer.Option(help="Id in the counting-authority registry.")],
    certified_capture: Annotated[
        Path,
        typer.Option(
            exists=True,
            dir_okay=False,
            readable=True,
            help="Evidence manifest for the captured Secretary of State statewide JSON export.",
        ),
    ],
    race_id: Annotated[
        list[str] | None,
        typer.Option(
            "--race-id",
            help=(
                "Required. Restrict ingestion to exactly these publication-eligible race IDs; "
                "every one must be found in the export. Only for races whose district crosses a "
                "county line (docs/RESULTS.md, 'Ingestion mechanics,' County scope) -- this "
                "command merges into an already-committed King-County-sourced results file "
                "rather than producing one from scratch."
            ),
        ),
    ] = None,
    inventory_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("data/normalized/wa-2026-primary-inventory.json"),
    authority_registry_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("config/authorities/default.yaml"),
    storage_root: Annotated[Path, typer.Option(file_okay=False)] = Path("data/snapshots"),
    output_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/results"),
) -> None:
    """Merge the Secretary of State's statewide export into an already-committed
    `data/results/<election-id>.yaml`, for races whose district crosses a county
    line and so needs the true statewide total rather than King County's own
    partial tally (docs/RESULTS.md, "Ingestion mechanics," County scope; issue
    #417).

    Requires `results ingest` to have already produced the target file --
    this command merges into it rather than building one from scratch, and
    aborts if it does not exist or if any `--race-id` is already present in
    it.
    """
    try:
        if not race_id:
            raise ValueError("results ingest-secretary-of-state requires at least one --race-id")
        inventory = read_inventory(inventory_path)
        if inventory.election.id != election_id:
            raise ValueError(f"inventory belongs to {inventory.election.id!r}, not {election_id!r}")
        authority_registry = read_authority_registry(authority_registry_path)
        authority = next(
            (item for item in authority_registry.authorities if item.id == authority_id), None
        )
        if authority is None:
            raise ValueError(f"unknown authority id {authority_id!r}")

        output_path = output_dir / f"{election_id}.yaml"
        if not output_path.is_file():
            raise ValueError(
                f"{output_path} does not exist; run 'results ingest' first to produce it"
            )
        existing = read_results(output_path)
        if not isinstance(existing, ElectionResults):
            raise ValueError("certified ingestion cannot merge into preliminary results")
        if existing.election_id != election_id:
            raise ValueError(
                f"{output_path} belongs to {existing.election_id!r}, not {election_id!r}"
            )

        certified_manifest = _admit_captured_manifest(certified_capture, storage_root, "certified")
        json_content = read_capture_bytes(certified_manifest, storage_root)

        new_capture = ResultsCapture(
            kind="certified",
            captured_at=certified_manifest.retrieved_at,
            evidence=str(certified_capture),
        )
        new_races = build_sos_race_results(
            json_content,
            inventory,
            authority=authority.name,
            capture_evidence=str(certified_capture),
            expected_race_ids=frozenset(race_id),
        )
        results = merge_race_results(existing, new_races, new_capture)
        validate_results_inventory(results, inventory)
        validate_results_evidence(results)
        _write_generated_yaml(output_path, results.model_dump(mode="json"))
    except (OSError, ValidationError, ValueError, ResultsIngestError) as error:
        typer.echo(f"results ingest-secretary-of-state failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"results: {output_path} ({results.election_id}, {results.status}, "
        f"{len(results.races)} races)"
    )


@analytics_app.command("export")
def analytics_export(
    day: Annotated[
        str | None,
        typer.Option(
            "--date",
            help="Archive exactly this UTC date (YYYY-MM-DD) instead of every missing day.",
        ),
    ] = None,
    as_of: Annotated[str | None, typer.Option(help="Treat this ISO 8601 date as today.")] = None,
    archive_dir: Annotated[Path, typer.Option(file_okay=False)] = ARCHIVE_DIR,
) -> None:
    """Archive every in-window UTC day that is not archived yet (O9 follow-up, #381).

    Manual investigations use a separate --archive-dir from the retired
    repository history (docs/MONITORING.md). Missed in-window days are fetched;
    expired interior dates are explained separately under that directory's gaps/.
    A later export retries any day an earlier run left unwritten.

    An already-archived day is never re-fetched. Byte-identity across runs is
    then a property of not asking again, rather than a bet that Cloudflare
    returns identical aggregates for a past day forever.
    """
    try:
        today = date.fromisoformat(as_of) if as_of is not None else datetime.now(UTC).date()
        newest = newest_complete_day(today)
        requested = [date.fromisoformat(day)] if day is not None else None
        if requested is not None and requested[0] > newest:
            raise ValueError(
                f"{requested[0].isoformat()} is not a complete UTC day yet; "
                "archiving it would record a partial count"
            )
        already = archived_dates(archive_dir)
        pending = (
            [candidate for candidate in requested if candidate not in already]
            if requested is not None
            else missing_dates(as_of=today, archived=already)
        )
    except ValueError as error:
        typer.echo(f"analytics export failed: {error}", err=True)
        raise typer.Exit(code=1) from error

    written: list[Path] = []
    # The newest complete day's empty answer is left for retry; the policy
    # boundary and its rationale live in `newest_complete_day` (issue #398).
    # For older days, an empty answer is ambiguous: it is what a day outside
    # the retention window returns, and also what a day with no traffic returns.
    # The discriminator is whether some *older* day is known to be readable. If
    # one is, this day is inside the window and its zero is real, so it is
    # archived as a zero — a gap there would say "nobody looked" about a day
    # somebody did look at, and would break the no-gaps contract. If none is,
    # the day is past the edge of the window and is skipped.
    #
    # `RETENTION_DAYS` is a confirmed observation rather than a documented
    # guarantee (docs/MONITORING.md), so the oldest day or two of any run can
    # legitimately answer empty. That is the case this exists to absorb.
    #
    # Only days inside the *current* window count as that evidence. Seeding
    # from the whole archive would pin this to the oldest file ever written and
    # never lower it; since no candidate is ever older than the window floor,
    # every empty answer would then read as a real zero and the skip could
    # never fire again. That needs a long schedule outage to surface — which is
    # exactly when days are aging out unnoticed.
    aged_out: list[date] = []
    unsettled: list[date] = []
    zeroed: list[date] = []
    floor = window_floor(today)
    oldest_with_data = min((day for day in already if day >= floor), default=None)
    try:
        # Resolved before the first fetch and before any write, so a missing
        # or unscoped credential fails with an empty archive, never a partial
        # one.
        zone = open_analytics_zone() if pending else None
        for candidate in pending:
            assert zone is not None
            rollup = zone.archive_day(candidate, as_of=today)
            if rollup is None:
                if candidate == newest:
                    unsettled.append(candidate)
                    continue
                if oldest_with_data is None or oldest_with_data >= candidate:
                    aged_out.append(candidate)
                    continue
                zeroed.append(candidate)
                rollup = DailyRollup.empty(candidate)
            elif oldest_with_data is None or candidate < oldest_with_data:
                oldest_with_data = candidate
            written.append(write_rollup(archive_dir, rollup))
        gap_path = record_expired_gaps(archive_dir, as_of=today)
    except (OSError, ValidationError, ValueError) as error:
        # The credential is named on every failure, not only the ones this
        # process can attribute to it: the operator's next move is the same
        # either way, and a transport error carrying no hint reads as a bug in
        # the exporter (issue #381).
        typer.echo(
            f"analytics export failed: {error} "
            f"[check {TOKEN_VARIABLE}; {len(written)} day(s) archived before the failure]",
            err=True,
        )
        raise typer.Exit(code=1) from error

    if gap_path is not None:
        typer.echo(f"analytics export: expired gap dates recorded -> {gap_path}")

    # A named date gets an exit code about that date; a sweep reports every
    # skipped day while retaining the other days it could archive.
    for candidate in unsettled:
        typer.echo(
            f"analytics export: no data for {candidate.isoformat()}; daily aggregation may "
            "still be settling; left unwritten, retry a later manual export",
            err=True,
        )
    for candidate in aged_out:
        typer.echo(
            f"analytics export: no data for {candidate.isoformat()}; treating it as older "
            f"than the {RETENTION_DAYS}-day window",
            err=True,
        )
    if requested is not None and (aged_out or unsettled):
        typer.echo(
            f"analytics export failed: {requested[0].isoformat()} was not archived; "
            "see the reason above",
            err=True,
        )
        raise typer.Exit(code=1)

    typer.echo(
        f"analytics export: {len(written)} archived ({len(zeroed)} with no traffic), "
        f"{len(aged_out)} past the window, "
        f"{len(unsettled)} awaiting retry, "
        f"{len(already)} already present -> {archive_dir}"
    )


def _admit_captured_manifest(path: Path, storage_root: Path, label: str) -> CapturedManifest:
    """Read and hash-verify one evidence manifest for `results ingest`,
    rejecting an "unavailable" record — the lane's own admission that
    nothing was captured, which a results file may never cite as if it were
    real evidence. Shared by the certified and optional election-night
    capture paths so both are guarded identically; the duplication this
    replaced is exactly how the election-night path went unverified for a
    fix cycle. Official-authority captures live in the tracked repository
    store (issue #357); `verify_capture` resolves that from the manifest's own
    scope, so only the local root is passed here."""
    manifest = read_capture_manifest(path)
    if not isinstance(manifest, CapturedManifest):
        raise ValueError(f"{label} capture must be a captured, not unavailable, manifest")
    verify_capture(manifest, storage_root)
    return manifest


@normalize_app.command("validate")
def normalize_validate(
    dataset_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
) -> None:
    """Validate a complete canonical dataset and all cross-record references."""
    try:
        dataset = CanonicalDataset.model_validate(read_json(dataset_path))
    except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError) as error:
        typer.echo(f"canonical dataset invalid: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"canonical dataset: valid ({len(dataset.claims)} claims, "
        f"{len(dataset.endorsements)} endorsements, "
        f"{len(dataset.review_items)} review items)"
    )


@normalize_app.command("match")
def normalize_match(
    claim_path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    created_at: Annotated[str, typer.Option(help="Review timestamp in ISO 8601 format.")],
    inventory_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("data/normalized/wa-2026-primary-inventory.json"),
    registry_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "config/sources/default.yaml"
    ),
    manifest_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/manifests/evidence"),
    queue_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/review/queue"),
    output_dir: Annotated[Path, typer.Option(file_okay=False)] = Path(
        "data/normalized/endorsements"
    ),
) -> None:
    """Normalize one extracted claim, queuing any ambiguity instead of guessing."""
    try:
        claim = read_record(claim_path, ExtractedClaim)
        inventory = read_inventory(inventory_path)
        registry = read_source_registry(registry_path)
        validate_registry_inventory(registry, inventory)
        capture = read_capture_manifest(manifest_dir / f"{claim.capture_id}.json")
        normalization = normalize_claim(
            claim,
            inventory,
            capture,
            created_at=_parse_aware_datetime(created_at),
            source_registry=registry,
        )
        if normalization.match.review_item is not None:
            output = write_review_item(normalization.match.review_item, queue_dir)
            typer.echo(f"normalization review queued: {output}")
            return
        if normalization.endorsement is None:
            raise ValueError("claim produced neither an endorsement nor a review item")
        output = write_record(normalization.endorsement, output_dir)
    except (OSError, ValidationError, ValueError) as error:
        typer.echo(f"claim normalization failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"normalized endorsement: {output}")


@review_app.command("list")
def review_list(
    queue_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/review/queue"),
    decisions_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/review/decisions"),
) -> None:
    """List unresolved review items in stable record-ID order."""
    try:
        items = unresolved_review_items(queue_dir, decisions_dir)
    except ValueError as error:
        typer.echo(f"review queue invalid: {error}", err=True)
        raise typer.Exit(code=1) from error
    if not items:
        typer.echo("review queue: empty")
        return
    for item in items:
        typer.echo(f"{item.id}\t{item.severity}\t{item.reason}\t{item.summary}")


@review_app.command("show")
def review_show(
    record_id: Annotated[str, typer.Argument()],
    queue_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/review/queue"),
) -> None:
    """Show one review record, including evidence and competing matches."""
    try:
        item = _read_review_item(record_id, queue_dir)
    except ValueError as error:
        typer.echo(f"review item invalid: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(canonical_json_bytes(item.model_dump(mode="json")).decode(), nl=False)


@review_app.command("approve")
def review_approve(
    record_id: Annotated[str, typer.Argument()],
    author: Annotated[str, typer.Option()],
    reason: Annotated[str, typer.Option()],
    evidence: Annotated[str, typer.Option()],
    created_at: Annotated[str, typer.Option(help="Decision timestamp in ISO 8601 format.")],
    race_id: Annotated[str, typer.Option(help="Authoritative race selected by the reviewer.")],
    status: Annotated[str, typer.Option(help="Resolved canonical endorsement status.")],
    claim_path: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, readable=True, help="Extracted claim JSON."),
    ],
    candidate_id: Annotated[list[str] | None, typer.Option("--candidate-id")] = None,
    inventory_path: Annotated[
        Path, typer.Option(exists=True, dir_okay=False, readable=True)
    ] = Path("data/normalized/wa-2026-primary-inventory.json"),
    registry_path: Annotated[Path, typer.Option(exists=True, dir_okay=False, readable=True)] = Path(
        "config/sources/default.yaml"
    ),
    manifest_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/manifests/evidence"),
    queue_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/review/queue"),
    decisions_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/review/decisions"),
) -> None:
    """Append an approval for one unresolved review item."""
    _record_review_decision(
        record_id,
        "approve",
        author,
        reason,
        evidence,
        created_at,
        queue_dir,
        decisions_dir,
        resolution={
            "race_id": race_id,
            "status": status,
            "candidate_ids": candidate_id or [],
        },
        approval_context=(claim_path, inventory_path, registry_path, manifest_dir),
    )


@review_app.command("reject")
def review_reject(
    record_id: Annotated[str, typer.Argument()],
    author: Annotated[str, typer.Option()],
    reason: Annotated[str, typer.Option()],
    evidence: Annotated[str, typer.Option()],
    created_at: Annotated[str, typer.Option(help="Decision timestamp in ISO 8601 format.")],
    queue_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/review/queue"),
    decisions_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/review/decisions"),
) -> None:
    """Append a rejection for one unresolved review item."""
    _record_review_decision(
        record_id,
        "reject",
        author,
        reason,
        evidence,
        created_at,
        queue_dir,
        decisions_dir,
        resolution=None,
        approval_context=None,
    )


@review_app.command("override")
def review_override(
    target_record_id: Annotated[str, typer.Argument()],
    field: Annotated[str, typer.Option()],
    old_value: Annotated[str, typer.Option(help="Previous value encoded as JSON.")],
    new_value: Annotated[str, typer.Option(help="Replacement value encoded as JSON.")],
    reason: Annotated[str, typer.Option()],
    evidence: Annotated[str, typer.Option()],
    author: Annotated[str, typer.Option()],
    created_at: Annotated[str, typer.Option(help="Override timestamp in ISO 8601 format.")],
    target_path: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, readable=True, help="Canonical target JSON."),
    ],
    manifest_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/manifests/evidence"),
    overrides_dir: Annotated[Path, typer.Option(file_okay=False)] = Path("data/overrides"),
) -> None:
    """Append an explicit field override with complete audit metadata."""
    try:
        target_record = _read_override_target(target_path, target_record_id)
        target = target_record.model_dump(mode="json")
        parsed_old_value = _parse_json_value(old_value)
        parsed_new_value = _parse_json_value(new_value)
        override_time = _parse_aware_datetime(created_at)
        if override_time < _override_lower_bound(target_record, manifest_dir):
            raise ValueError("override timestamp cannot predate its canonical target")
        with _locked_override_field(overrides_dir, target_record_id, field):
            existing = list_records(overrides_dir, OverrideRecord)
            related = [
                item
                for item in existing
                if item.target_record_id == target_record_id and item.field == field
            ]
            if related and override_time <= max(item.created_at for item in related):
                raise ValueError("override timestamp must be later than the current chain head")
            current_value = _current_override_value(
                target,
                target_record_id,
                field,
                existing,
            )
            if current_value != parsed_old_value:
                raise ValueError("override old value does not match the target's current value")
            record = new_override(
                target_record_id=target_record_id,
                field=field,
                old_value=parsed_old_value,
                new_value=parsed_new_value,
                reason=reason,
                evidence=evidence,
                author=author,
                created_at=override_time,
            )
            _validate_projected_override(target_record, existing, record)
            output = write_record(record, overrides_dir)
    except (OSError, ValidationError, ValueError) as error:
        typer.echo(f"review override failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"review override: {output}")


def _require_registered_source(
    source_id: str,
    registry_path: Path,
    *,
    authority_registry_path: Path | None = None,
) -> None:
    """Accept an id registered as either an endorsement source or a counting
    authority (docs/EVIDENCE_CAPTURE.md, "Counting authorities") — the two
    registries are deliberately separate, so this is the only place either
    is consulted for capture eligibility."""
    registry = read_source_registry(registry_path)
    if source_id in {source.id for source in registry.sources}:
        return
    if authority_registry_path is not None and authority_registry_path.exists():
        authority_registry = read_authority_registry(authority_registry_path)
        if source_id in authority_registry.authority_ids():
            return
    raise ValueError(f"unknown source id {source_id!r}")


def _read_review_item(record_id: str, queue_dir: Path) -> ReviewItem:
    if re.fullmatch(r"review-[0-9a-f]{16}", record_id) is None:
        raise ValueError("review record ID has an invalid format")
    item = next((item for item in list_review_items(queue_dir) if item.id == record_id), None)
    if item is None:
        raise ValueError(f"unknown review item {record_id!r}")
    return item


def _record_review_decision(
    record_id: str,
    action: str,
    author: str,
    reason: str,
    evidence: str,
    created_at: str,
    queue_dir: Path,
    decisions_dir: Path,
    resolution: dict[str, Any] | None,
    approval_context: tuple[Path, Path, Path, Path] | None,
) -> None:
    try:
        item = _read_review_item(record_id, queue_dir)
        decisions = list_review_decisions(decisions_dir)
        if any(decision.review_item_id == record_id for decision in decisions):
            raise ValueError(f"review item {record_id!r} already has a terminal decision")
        decision_time = _parse_aware_datetime(created_at)
        if decision_time < item.created_at:
            raise ValueError("review decision cannot predate its review item")
        resolution_payload: dict[str, Any] | None = None
        if resolution is not None:
            candidate_ids = cast(list[str], resolution["candidate_ids"])
            resolution_payload = {
                **resolution,
                "allocation": equal_allocation(candidate_ids) if candidate_ids else {},
            }
        decision = new_review_decision(
            review_item_id=record_id,
            action=action,
            author=author,
            reason=reason,
            evidence=evidence,
            created_at=decision_time,
            resolution=resolution_payload,
        )
        if approval_context is not None:
            claim_path, inventory_path, registry_path, manifest_dir = approval_context
            claim = read_record(claim_path, ExtractedClaim)
            if claim.id != item.claim_id:
                raise ValueError("approval claim does not match the review item")
            inventory = read_inventory(inventory_path)
            registry = read_source_registry(registry_path)
            validate_registry_inventory(registry, inventory)
            capture = read_capture_manifest(manifest_dir / f"{claim.capture_id}.json")
            CanonicalDataset(
                inventory=inventory,
                source_registry=registry,
                captures=[capture],
                claims=[claim],
                endorsements=[],
                review_items=[item],
                review_decisions=[decision],
            )
        output = write_review_decision(decision, decisions_dir)
    except (OSError, ValidationError, ValueError) as error:
        typer.echo(f"review decision failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"review decision: {output}")


def _parse_aware_datetime(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError("timestamp must use ISO 8601 format") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp must include a UTC offset")
    return parsed


def _score_timestamp(value: str | None) -> datetime:
    if value is not None:
        return _parse_aware_datetime(value)
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch is None:
        raise ValueError("scoring requires --computed-at or SOURCE_DATE_EPOCH")
    try:
        seconds = int(epoch)
        return datetime.fromtimestamp(seconds, tz=UTC)
    except (ValueError, OverflowError, OSError) as error:
        raise ValueError("SOURCE_DATE_EPOCH must be a supported integer Unix timestamp") from error


def _git_commit() -> str:
    environment_commit = os.environ.get("GITHUB_SHA")
    if environment_commit:
        return environment_commit
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    commit = result.stdout.strip()
    if not commit:
        raise ValueError("git returned an empty revision")
    return commit


def _write_generated_json(path: Path, value: object) -> None:
    _write_generated_bytes(path, canonical_json_bytes(value))


def _write_generated_yaml(path: Path, value: object) -> None:
    _write_generated_bytes(path, yaml.safe_dump(value, sort_keys=True).encode())


def _parse_json_value(value: str) -> Any:
    try:
        parsed: Any = json.loads(value, parse_constant=_reject_json_constant)
    except (json.JSONDecodeError, ValueError) as error:
        raise ValueError("override values must be valid JSON") from error
    return parsed


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"non-finite JSON number {value!r} is not allowed")


def _read_override_target(
    path: Path,
    record_id: str,
) -> ExtractedClaim | NormalizedEndorsement | ReviewItem | ReviewDecision:
    raw: Any = read_json(path)
    if not isinstance(raw, dict):
        raise ValueError("override target must be a JSON object")
    raw_target = cast(dict[str, Any], raw)
    record_type: type[ExtractedClaim | NormalizedEndorsement | ReviewItem | ReviewDecision]
    if record_id.startswith("claim-"):
        record_type = ExtractedClaim
    elif record_id.startswith("endorsement-"):
        record_type = NormalizedEndorsement
    elif record_id.startswith("review-"):
        record_type = ReviewItem
    elif record_id.startswith("decision-"):
        record_type = ReviewDecision
    else:
        raise ValueError("override target uses an unsupported canonical record type")
    target_record = record_type.model_validate(raw_target)
    if target_record.id != record_id:
        raise ValueError("override target ID does not match the target file")
    expected_filename = (
        f"{target_record.claim_id}.json"
        if isinstance(target_record, ReviewItem)
        else f"{target_record.review_item_id}.json"
        if isinstance(target_record, ReviewDecision)
        else f"{target_record.id}.json"
    )
    if path.name != expected_filename:
        raise ValueError("override target filename does not match canonical storage identity")
    return target_record


@contextmanager
def _locked_override_field(
    overrides_dir: Path,
    record_id: str,
    field: str,
) -> Generator[None, None, None]:
    lock_dir = Path(tempfile.gettempdir()) / "seattle-election-guide-locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(f"{overrides_dir.resolve()}\0{record_id}\0{field}".encode()).hexdigest()
    lock_path = lock_dir / f"{digest}.lock"
    with lock_path.open("a+b") as lock:
        _set_file_lock(lock, acquire=True)
        try:
            yield
        finally:
            _set_file_lock(lock, acquire=False)


def _set_file_lock(lock: Any, *, acquire: bool) -> None:
    if os.name == "nt":
        locking: Any = importlib.import_module("msvcrt")
        lock.seek(0)
        if lock.read(1) == b"":
            lock.write(b"\0")
            lock.flush()
        lock.seek(0)
        mode = locking.LK_LOCK if acquire else locking.LK_UNLCK
        locking.locking(lock.fileno(), mode, 1)
        return
    locking = importlib.import_module("fcntl")
    mode = locking.LOCK_EX if acquire else locking.LOCK_UN
    locking.flock(lock.fileno(), mode)


def _override_lower_bound(
    target: ExtractedClaim | NormalizedEndorsement | ReviewItem | ReviewDecision,
    manifest_dir: Path,
) -> datetime:
    if isinstance(target, (ExtractedClaim, NormalizedEndorsement)):
        capture_id = (
            target.capture_id if isinstance(target, ExtractedClaim) else target.source_capture_id
        )
        return read_capture_manifest(manifest_dir / f"{capture_id}.json").retrieved_at
    return target.created_at


def _validate_projected_override(
    target: ExtractedClaim | NormalizedEndorsement | ReviewItem | ReviewDecision,
    existing: list[OverrideRecord],
    proposed: OverrideRecord,
) -> None:
    projected = target.model_dump(mode="json")
    for override in sorted((*existing, proposed), key=lambda item: (item.created_at, item.id)):
        if override.target_record_id != target.id:
            continue
        if projected.get(override.field) != override.old_value:
            raise ValueError("override chain has a stale old value")
        projected[override.field] = override.new_value
    type(target).model_validate(projected, context={"skip_record_identity": True})


def _current_override_value(
    target: dict[str, Any],
    record_id: str,
    field: str,
    overrides: list[OverrideRecord],
) -> Any:
    if field == "id":
        raise ValueError("record identity cannot be overridden")
    if field not in target:
        raise ValueError(f"override target has no field {field!r}")
    current = target[field]
    for existing in sorted(overrides, key=lambda item: (item.created_at, item.id)):
        if existing.target_record_id != record_id or existing.field != field:
            continue
        if existing.old_value != current:
            raise ValueError("existing override history has a stale old value")
        current = existing.new_value
    return current

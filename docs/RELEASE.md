# General release audit and publication

The release workflow turns the reviewed source-decision ledger into a reproducible public bundle.
It does not imply comprehensive source coverage. Gaps remain visible in the guide and in
`release-status.json`; missing coverage is never counted as opposition.

The [canonical source-access policy](../SOURCE_POLICY.md#verified-endorsements-survive-failed-access)
retains the latest verified endorsement evidence when a later request fails; access alone creates
no publication block. Release notes' reviewed-extract counts, unresolved-review count and access/
discovery section describe the canonical release inputs, not the latest recurring verification
archive. `None` in that section establishes no current source access or recovery. The production
probe's data-freshness check measures the release manifest's build time, not a publisher's last
successful check. Consult the immutable verification observations for actual failures, last success,
limitations and retry counts; none of these release summaries supplies #497 scheduled reuse.

## Public update log

Compare the candidate with the currently published guide before publication. An actual change
to election information requires a fresh dated/headlined entry in the affected election's served
`/updates/` page. Additions, changed counts/shares, source/evidence coverage and results qualify
even when the leader is unchanged. Software-only changes and unchanged verification do not.
The [editorial/schema contract](RESULTS.md#the-updates-page) owns the distinction. Information
corrections caused by software still require an entry; explain the incorrect displayed facts.

`make check-updates` runs in required Publication build CI and again before serialized upload.
It authenticates the complete baseline and candidate deployment asset sets and every asset hash.
No missing baseline, unavailable production, hash mismatch, expired upgrade artifact or mismatched
served source falls back to a tag, candidate inputs or newer main. The production manifest must
match the last verified automatic-release upload, not a later successful job that skipped upload.

Snapshot schema `2.0` retains full aggregate/race page hashes for audit and adds a separate
information fingerprint for every monitored page. The admission comparison uses actual served
election text, evidence/affected-page destinations, election/certification dates, race membership,
contested status and source-row facts, plus semantic panel/source/race/personalization payload
facts. Markup structure, CSS, executable code, software assets, shell controls, URL capabilities
and observation/review freshness are software history and do not independently demand entries.
Source panel identity, decisions, allocations, actual counts/shares, coverage, evidence and
certified-result text remain compared. Formatting whitespace/comments and build stamps are
normalized. Literal preformatted text and visible inline word separators remain significant.

This is a narrow information-presence gate, not a proof of the meaning of arbitrary CSS or code.
Required rendering/client/visual validation and independent review still verify that software does
not materially misrepresent election information. When it does, the editorial correction rule
applies even if identical static facts remain embedded in the page. Never invent a filler entry,
skip a failed check or weaken another rendering/validation contract.

Snapshot schema `3.0` additionally compares content-addressed original-result receipts by
SHA-256 identity when their GitHub URL uses this repository, the page's exact declared source
commit, the official `sha256/<prefix>/<hash>` path, and the results block. A software-only
source revision cannot turn the same immutable bytes into new election information. Wrong
commit pins, malformed paths, other repositories, other citation regions, changed original
hashes, counts, clocks and substantive result text remain compared. Release admission still
validates the captured original bytes and complete source tree; this is not a link exemption.

Snapshot schema `4.0` also excludes only the formatted verification clock after “Last checked”
inside the existing result `data-preliminary-recency` span. It preserves the surrounding
status, count and export clocks, authority, other text and evidence destinations. Unmarked,
malformed or non-result timestamps remain compared. This implements the unchanged-verification
rule above without adding a filler Updates entry or hiding changed election information.

Snapshot schema `6.0` implements #718's results-only automatic announcement rule. Recognized
Unofficial result count/export clocks, marked recency/status and correctly pinned content-addressed
original-result destinations are source metadata, not evidence that tallies changed. They remain
in the verified page bytes and retained result history but do not independently require an
Updates card. Counts/shares, certification, authority, unrecognized text, malformed/wrong-source
evidence URLs and facts outside that result region remain compared. Old policies, including5.0,
are verified under their original rules before deriving6.0 from the exact successful deployed
artifact; a candidate or current main cannot supply the missing baseline.

Snapshot schema `7.0` preserves every `6.0` election-information fingerprint and changes only
Updates entry identity (#728). Linked entries record their actual same-election permalink,
publication date and headline; comparison uses the permalink. Two genuine tally changes may
therefore share a date and a timestamp-free headline. Editing an existing entry's prose or date
never creates a fresh entry, and a concurrent information change still requires a fresh entry
and retention of all earlier identities. Legacy unlinked logs keep their date/headline identity.
The authored-schema meta record makes schema1.2's required headline links explicit; missing,
duplicate, unsafe, cross-election or multiple headline routes fail validation. Older snapshots
retain their original tuple shape and strict parser. Upgrading them requires the exact verified
successful deployed artifact and original-policy snapshot verification before deriving `7.0`.

Older `1.0`, `2.0` and `3.0` snapshots cannot be compared directly to the new fingerprints. The upgrade
must obtain the exact successful production artifact, verify it against the still-served manifest
and verified upload receipt, validate its original snapshot under its own policy against actual
pages, then derive `4.0` from those bytes. Missing/expired artifacts or source/asset mismatches
block this transition. After `4.0` ships, its authenticated durable snapshot again avoids
artifact-expiry dependence. Existing immutable release and deployment identities are unchanged.

The primary declaration explicitly opts into `updates_from_current_source`. Only its current
`/updates/` route uses the migrated authored schema1.1/1.2 log from this source. The immutable
primary ZIP, selected release/pins, original stored overview and election data remain unchanged. The
separate deployment `updates_projection` records the current source commit, authored-YAML hash
and original archive version; matching HTML meta records and an authored-record/archive link
make the distinction explicit. The deployment asset hash protects this new HTML. The original
primary release-manifest hash covers its original archive, never this new current-log projection.
Missing, mismatched or legacy authored overlay data fails closed; it cannot activate a historical
release or silently fall back to the embedded software feed. General Updates is authored in the
new current release normally. Source1.1 additionally renders every public historical HTML page
with current presentation over that same original election data. Its separate deployment3.0
`presentation` provenance and shared page meta bind the current renderer source/time to the original
archive source/version/manifest/model hashes. The Data updated footer and publisher clocks retain
their original meanings; Site updated describes current presentation. Staging tests compare input
bundle bytes and election facts and independently check both projection contracts.

Source1.1 confirmation and retained release evidence require the complete deterministic presentation
record inventory, bound to deployment asset hashes and canonical public request URLs. A successful
subset cannot qualify as a complete strict pass. Copied status bytes and generation must match their
original release manifest before supplying presentation time; historical statuses keep the same
byte binding. Original source1.0 confirmation semantics remain unchanged.
New Source1.1 static and worker responses include `Cache-Control: no-transform` so hosting email
obfuscation cannot rewrite the bytes checked by strict verification. Existing cache/security
headers, statuses and bodies are preserved; exact hashes remain required. See the
[hosting response contract](HOSTING.md#local-staging-and-preview) for Cloudflare's documented behavior.

The historical-presentation change retained Updates snapshot policy6.0. The later #728 permalink
identity policy7.0 preserves those same information fingerprints. Head/footer provenance, markup and
paint do not become election information. Original deployment2.0 baselines remain verified under
their own schema; older snapshot policies still require the exact authenticated deployed artifact
and original-policy verification before migration. The candidate, latest main or a re-rendered
historical model cannot replace missing original baseline evidence. Changed election facts still
require a fresh served same-election entry.

Updates itself is excluded from recursive information comparison. A reviewed history-only
migration may remove software announcements while retaining their complete original text, date,
provenance and identity in [the durable audit](audits/updates-676/classification.json). The report
truthfully states when previous public identities were removed. Such a removal cannot excuse
concurrent changed election information: a changed election still requires a fresh served entry
and retention of previous entry identities. Editing an old body or adding to another election
cannot satisfy that requirement. Review verifies that the entry explains the actual changes.

For an offline diagnostic against a retained production artifact:

```bash
uv run election-guide hosting check-updates dist/cloudflare-site \
  --baseline-site-dir dist/retained-production-site \
  --output-path dist/updates-check.json
```

CI and production always resolve the baseline from production; they do not use the diagnostic
override. `make check` remains offline and exercises the gate with fixtures.

### Result-clock placement policy

Snapshot schema `5.0` records exact supported count/export/certification clocks as facts
within each existing result block, independent of their approved badge or second-provenance-line
placement. It recognizes only the renderer's complete clock grammar in the existing status and
provenance elements. Status, each clock value and kind, tally/provenance text, evidence, unknown
wording and malformed clocks remain compared. Only a complete legacy export-only block with
no count clock may omit its single redundant missing-count-clock notice; contradictory notices
remain compared. An absent count clock stays absent in the facts. This permits the status-only badge
presentation without a filler information entry. All older policies, including `4.0`, require
the same exact authenticated original-site verification before migration to `5.0`.

## Audited inputs

`data/releases/wa-2026-general/source-decisions.yaml` contains reviewed structured transcriptions,
official URLs inherited from the frozen source registry, and short verification locators. Its
`captured_at` fields record when the reviewer actually checked each official publication. Optional
`evidence_excerpt` values are source text; the compiler never invents one from normalized values.
Because compilation imports a manual extract rather than issuing an HTTP request, its public
capture manifests do not claim an HTTP status. Full third-party HTML, PDF, browser, and restricted
captures remain outside Git.

A decision may supply a reviewed `evidence_url` when its supporting publication differs from
the registry's discovery page. The compiler groups that source's decisions by publication and
review provenance and creates a separate permitted factual extract for each group, so receipts
and exports open the supporting publication. Decisions without this field retain the registry URL
and its publication metadata. An explicit URL does not inherit the discovery page's publication or
update dates, and the compiler never infers URLs from free-text locators.

A decision may also supply all four provenance overrides: `captured_at`, `reviewed_at`, `reviewer`,
and `review_note`. They must be either all supplied or all absent/null. A complete tuple requires
an explicit valid `evidence_url` and nonblank `evidence_locator`; it cannot borrow these from the
source block. Reviewer and note text must be nonblank and respect the source-level length limits.
The decision tuple takes precedence over the source block. Without it, the existing source times
and source reviewer/note apply, with the ledger reviewer/note filling absent source values.
Omitted/null overrides serialize no new fields, preserving existing factual extracts and records.

Check and review times remain separate: `captured_at` records the actual official-publication
check, while `reviewed_at` records the named review, never an inferred publication date or extract
assembly time. Both timestamps must include a timezone; review cannot predate check, and neither
may exceed `data_as_of`. Every effective check must be at or after the registered discovery check.
The source block's own timestamp validations still apply, including when all its decisions supply
overrides. One source block per source and one decision per race within that block remain required.

Within a source, the factual-extract grouping key is the explicit URL (or its absence), effective
check time, and snapshot reviewer/note. Legacy snapshot reviewer/note retain their optional source
values before ledger fallback; complete overrides supply their explicit values. Group and decision
order follow their first appearance in the ledger. The snapshot header carries the group's check
and review attribution; projected decisions retain their URL, locator and excerpt but omit the four
override fields. Review time is excluded from the snapshot and retained on endorsements and, for
multi-candidate decisions, approvals. Changing only review time therefore preserves capture and
claim identity. Adding or changing a row within an existing identical group can change that
extract and its peers' identities; distinct provenance groups remain independent. This capability
does not add a counting source or change source-counting policy.

Compile the ledger after an editorial change:

```bash
uv run election-guide release compile \
  data/releases/wa-2026-general/source-decisions.yaml \
  --inventory-path data/normalized/wa-2026-general-inventory.json \
  --registry-path config/sources/wa-2026-general.yaml \
  --output-path data/normalized/wa-2026-general-canonical-dataset.json \
  --snapshot-root data/releases/wa-2026-general/snapshots \
  --manifest-dir data/releases/wa-2026-general/manifests
```

The compiler validates source eligibility, races, candidates, publication state, timestamps,
candidate allocation, and review provenance. It writes:

- `data/normalized/wa-2026-general-canonical-dataset.json`;
- content-addressed permitted extracts under
  `data/releases/wa-2026-general/snapshots/`; and
- immutable public capture records under `data/releases/wa-2026-general/manifests/`.

Multi-candidate decisions create a high-severity review item and a linked approval from the named
effective reviewer (decision override, source block, then ledger fallback). Their review items use
the effective check time; approvals and endorsements use the effective review time and note.
The canonical dataset therefore preserves the ambiguity boundary without leaving
publication-blocking work unresolved.

Verify exact fresh-checkout reproducibility without changing tracked files:

```bash
uv sync --frozen
uv run election-guide release verify \
  data/releases/wa-2026-general/source-decisions.yaml \
  --inventory-path data/normalized/wa-2026-general-inventory.json \
  --registry-path config/sources/wa-2026-general.yaml \
  --dataset-path data/normalized/wa-2026-general-canonical-dataset.json \
  --snapshot-root data/releases/wa-2026-general/snapshots \
  --manifest-dir data/releases/wa-2026-general/manifests
```

Verification recompiles into temporary storage and byte-compares the dataset, every permitted
snapshot, and every capture manifest. Publication of those three areas is transactional: a failed
swap restores the complete previous generation. CI runs verification and a repeated full release
build.

## Panel and registry identity

New publication view models carry two explicit identities. `source_panel_hash` is the stable
transport-facing panel hash used by personalized links and panel-version compatibility;
`source_registry_hash` is the SHA-256 of the complete validated registry, including mutable
discovery evidence. The browser payload receives only the stable panel hash because the complete
registry has no role in decoding a link or selecting sources.

New `release-status.json` and `release-manifest.json` files use schema 1.3 and require both hashes.
Release verification binds the status and manifest to the same `source_panel_id`,
`source_panel_hash`, and complete `source_registry_hash`; this detects a discovery-input change
even when the panel contract is unchanged. A discovery refresh therefore produces a new complete
release-input identity without requiring a new panel version.

Immutable release-manifest schemas 1.1 and 1.2 and release-status schema 1.2 remain readable. They
predate `source_registry_hash`, must not declare it, and retain their historical meaning rather
than being rewritten. Likewise, the archived primary's publication schema 1.9 and later schema
1.13 remain readable without the field, while new schema 1.14 publication metadata requires it.

## Prepare and review a release

Publication is automatic after merge. `config/hosting/site.yaml` selects the current release
and records the owning issue, previous published source, and SHA-256 bindings for reviewed
ledger, dataset, and registry bytes. Preparation supplies no editorial or baseline approval.

<!-- runbook-command:prepare -->
```bash
uv run election-guide release automation prepare --issue "$issue_number"
uv run election-guide release automation resolve
```

Preparation captures remote main's full SHA once, reads the declaration at that revision, and
reads all remote tag and release names, including draft release reservations. It selects the next
numeric election-scoped version above main and every occupied version. Repeating preparation
retains a higher unpublished proposal only for the same issue and previous published revision. It refreshes the derived panel and complete-registry
identities and binds the exact ledger, canonical-dataset, and registry file bytes with SHA-256.
Formatting-only changes to those files therefore require preparation again. It changes only the
current election declaration; archived declarations and their release pins remain intact.
The previous published tag is resolved from remote state to a full commit and must be an
ancestor of the checkout. Preparation fetches that exact object if it is missing locally.
It also fetches the selected named tag if absent, without fetching unrelated tags or
overwriting an existing tag, and verifies its peeled commit against the authenticated
published source. A conflicting local or fetched tag blocks preparation.
Preparation does not imply editorial or baseline approval.

If the selected declaration on captured main never published, preparation and admission may
recover its recorded `publication_request.previous_release_sha`. This requires complete,
successful remote tag and release enumeration proving that the failed version has neither
a tag nor any release reservation, including drafts. A missing local tag, failed API request,
or malformed or partial enumeration does not establish absence. The recorded source's exact
Git declaration must select the same election at a lower numeric version. That version must
have an actual published, non-prerelease GitHub Release, verified by the exact release-by-tag
resource with a matching tag name and positive release ID. Complete tag and release lists still
establish occupied names, draft reservations, and absence. Its peeled remote tag must equal the
recorded full source SHA and any declaration source pin. The recorded source must be an
ancestor of the exact captured main or comparison-base revision; ancestry only to a later
corrective checkout is insufficient.

Recovery retains the owning issue and verified published predecessor, selects a higher unused
version, and refreshes exact input-byte bindings. Admission may retain an equal
`PublicationRequest` payload only after this shared unpublished-base proof succeeds. Ordinary
published-base admission still requires a fresh request. Recovery never relaxes version
increments, clean-checkout or exact-source checks, reviewed input bindings, or archive pins.

Commit the reviewed declaration and its inputs together. Admission checks exact Git objects:

```bash
uv run election-guide release automation validate-request --base-sha "$base_sha"
```

Use a clean tracked checkout and the full comparison-base SHA. Admission rejects stale input
bindings and requires a fresh request with a version increment for changes under `src/`, `data/`,
`config/`, `scripts/`, or `.github/workflows/`, or to `Makefile`, `cliff.toml`, `pyproject.toml`,
`uv.lock`, `package.json`, `package-lock.json`, `wrangler.jsonc`, or `wrangler.toml`. This is a
conservative release policy: even a change in one of those paths that appears unrelated to the
rendered guide needs a declaration. A documentation/test-only change with an unchanged declaration
does not request a release. An absent request supports historical reading and never authorizes
automatic publication.

## Build and inspect before merge

Run `make check`, then commit the reviewed changes. From that clean candidate, run:

<!-- runbook-command:verify-general -->
```bash
make release-verify
make check-release-reproducible
uv run election-guide release automation resolve > dist/resolved.json
unzip -t "dist/reproducibility-a/$(jq -r .archive_name dist/resolved.json)"
test -f dist/reproducibility-a/bundle/RELEASE_NOTES.md
test -f dist/reproducibility-a/bundle/validation/rendering/rendering_validation_report.json
test -f dist/reproducibility-a/bundle/validation/rendering/screenshots/desktop.png
test -f dist/reproducibility-a/bundle/validation/rendering/screenshots/mobile.png
```

Inspect both screenshots, release notes, and validation reports before merging. PR CI retains
these as `candidate-review-<run>-<attempt>` for seven days. There is no mandatory screenshot
attestation after merge. The reproducibility gate compares two complete builds using the
commit-derived timestamp. Only the existing desktop/mobile rasterized screenshots are excluded
from deterministic comparison; both remain inside the whole-bundle digest and canonical ZIP.
The guarantee applies to the Linux deployment environment.

<!-- runbook-command:stage-candidate -->
```bash
source_sha="$(git rev-parse HEAD)"
make hosting-stage
uv run election-guide hosting verify \
  config/hosting/site.yaml \
  dist/cloudflare-site \
  --expected-git-commit "$source_sha"
```

## Latest manual publication boundary

The retained manual history ends at `2026-general.10`, published from
`c5a5252202d0f78bcec5e54f9f6d0dfe0841d481` with ZIP SHA-256
`466efd641d2f190f5030e6d7e8b29d58bd4dff0d96e521af51dd0c3b950b161e`.
Its reviewed input hashes and Updates backfill evidence remain in
[the backfill publication record](UPDATES_BACKFILL_RELEASE_2026-10-16.md).
At that boundary the primary used the canonical `2026-primary.4` source, manifest, and whole-bundle
pins from that publication. Preserve these archives and all earlier manual releases unchanged;
preparation chooses the next unused general version from current remote metadata.

An archived-election data correction needs a new immutable archive built from a clean merged
source, followed by a protected PR recording pins from its downloaded published asset.
The [primary meter refresh sequence](PRIMARY_METER_REFRESH_2026-10-22.md) records the
staged Updates preparation and activation required when current code renders an
archive's race pages while its overview and Updates remained frozen in that archive.
Under #721, presentation-only corrections instead use source1.1/deployment3.0 over the same verified
archive. Original source1.0/deployment2.0 reading and exact-source verification-only recovery remain
available. Neither path changes the automatic current-general publication boundary.

## Automatic delivery and evidence

The five independent CI lanes feed the stable `check` status. A reviewed release request on
main then runs `publish`, `publication-evidence`, `deploy`, and `finalize`. The tag, archive,
staged current bundle, uploaded commit, and expected production commit all identify the same
full merged `source_sha`. Documentation/test-only main commits run CI without another release.
The merged-source and lane admission reads enumerate every GitHub API page before their respective
validation. If `gh` exits with `unexpected end of JSON input` during one of these read-only paginated
GETs, admission retries the entire listing up to three attempts. A failed attempt's partial
response is discarded; exhausted reads and malformed pages stop admission. Ambiguous PR matches
and invalid lineage prevent source and producer records from being captured.

All non-PR CI runs and verification-only recovery dispatches share `verified-release-mainline`,
`queue: max`, and `cancel-in-progress: false`, serializing their durable evidence writes.
PR runs stay parallel. The queue supports 100 pending runs;
queue exhaustion is a delivery failure to investigate, never a silently discarded request.
Artifact names include producing run and attempt; consumers use captured IDs and independently
verify wrapper digests, workflow/repository identity, and attempt time boundaries. A wrapper
ZIP digest is distinct from the release asset digest. Wrapper downloads use unique managed
temporary storage outside the checkout and remove it on success and failure; extracted
artifacts remain in the requested output directory.

The fresh `capture-artifact` CLI entrypoint opts into an initial metadata read that
retries only the typed `gh` exit-1 `Not Found (HTTP 404)` response, for at most
three reads of the same exact ID
with 5- then 10-second backoff. Retry logs identify the endpoint and failed attempt;
other errors and exhausted reads remain nonzero. This is visibility-lag handling,
not proof of the GitHub backend cause. Metadata parsing and all subsequent identity,
expiry, digest, source/attempt and wrapper checks are unchanged and are not restarted.
No upload, production-probe, credential or request-timeout policy changes. Backoff
adds at most 15 seconds; existing request durations still apply. Core captures default
to fail-fast, so `fetch-artifact` and retained upload-report recovery do not opt in.

The publisher creates or resumes only an owned matching draft, verifies its canonical ZIP,
then publishes it. Existing archives and their screenshot bytes remain immutable. Durable
publication evidence on the owning issue must complete before upload. The final selection check
rejects stale candidates and a disabled upload switch yields `deployment_paused`; a newer
selected declaration yields `superseded`. Neither state is a successful deployment.

The owning number may identify an issue or a pull request. Durable receipts use GitHub's
[issue-comment API](https://docs.github.com/en/rest/issues/comments#create-an-issue-comment)
for either owner. Trusted publication-evidence, finalization, and verification-recovery jobs
therefore declare both `issues: write` and `pull-requests: write`; deployment declares read
access through its existing `issues: read` grant to verify the receipts, with no new
pull-request permission. Job permission maps replace the workflow defaults,
so each declares its own required access. These grants retain the main-only delivery boundaries
and verification recovery's prohibition on rebuilding or uploading. A published archive whose
durable evidence failed is still incomplete delivery; it supplies no production acceptance (#644).

The production environment permits only main, with no extra Publish approval. Cloudflare
credentials exist only on the one pinned upload step. It saves the validated upload receipt,
stdout/stderr and upload time before recording the unique Pages URL on its owned GitHub deployment.
A failed status write leaves that exact upload recoverable from the retained artifact. Uncertain upload
outcomes require operator verification before another upload. Finalization waits at most
120 seconds for two consecutive complete strict probes at least five seconds apart and retains
all failed observations. GitHub deployment success follows durable verified evidence only.

Publication receipts include the release asset digest/ID/size, source/input hashes, canonical
bundle and manifest hashes, CI run and artifact IDs/digests. Upload/final receipts add deployment
ID, unique URL, upload time, and complete production-wait.json evidence. Local receipt writes,
probe failures, or durable issue-write failures fail delivery even when `check` is green.
Failure artifacts are retained with `always()` for seven days; issue evidence is durable.

## Recovery

Never move a tag, overwrite an archive, replace an asset, or substitute newer main. If candidate
artifacts expire before upload, rerun the original CI run or dispatch trusted main CI with its
captured source fixed through every fresh lane and build:

<!-- runbook-command:recover-candidate -->
```bash
gh workflow run ci.yml --ref main -f source_sha="$source_sha"
```

This requires the original reviewed request at an exact merged main ancestor. It rebuilds and
verifies that source and compares an existing archive against its canonical deterministic content.
Fresh attempt artifacts get fresh receipts; their stable archive identity must agree with earlier
evidence. The current checkout or latest main is never substituted for the candidate.

After any upload, retry only verification and evidence, using the original producing run/attempt:

<!-- runbook-command:retry-evidence -->
```bash
gh workflow run verify-release.yml --ref main \
  -f issue="$issue_number" \
  -f release_version="$release_version" \
  -f source_sha="$source_sha" \
  -f run_id="$run_id" \
  -f run_attempt="$run_attempt"
```

Verification-only uses trusted workflow code from main and the declaration from the original
Git object. It loads immutable upload evidence or reconstructs it only from one matching owned
deployment and an authenticated retained successful upload report. The retained receipt, when
present, must match the report exactly. An absent initial status can be recovered; existing
in-progress or success status URLs must agree with the upload. Missing, conflicting or ambiguous
evidence fails closed.
It never builds, republishes, uploads, or relabels the original upload producer.

### Historical evidence compatibility

Current readers accept the original v1 report/index/seal groups and bounded v2
compressed envelopes. The reader rollout kept writers v1 and passed deployed
historical compatibility proof before the separate v2 writer rollout. New ordinary
operations use one deterministic gzip/base64 envelope per checkpoint: publication,
upload recorded before probes, and verified finalization. Each envelope retains
the original canonical receipt/report bytes, hashes and producer identities.
Existing comments are never edited or deleted. Seven-day Actions artifacts do not
replace durable issue evidence.

Bodies stay below 60,000 characters. The format allows at most 16 reports,
8 MiB per report, 16 MiB decoded and 4 MiB compressed. Larger valid envelopes use
32,768-byte parts (at most 128) followed by a seal naming their actual comment IDs
and hashes; oversized input fails rather than being truncated. Matching completed
records are reused without posting. An incomplete v1 group continues as v1.
After an uncertain POST, the writer rereads complete authenticated issue custody
before proceeding: it reuses only an exact stored record, and fails nonzero if
storage remains missing or conflicting. Failed retention cannot mark deployment
success. These transport changes preserve all admission and strict probe gates.
The separate pre-upload failure disposition protocol retains its existing v1
report/index/seal representation and interrupted-recording recovery.

Historical-source CI executes that source's reader code. Before requesting such
a recovery after compressed evidence exists, run the supported preparation mode
from current main and require its complete successful report:

<!-- runbook-command:prepare-historical-evidence -->
```bash
gh workflow run verify-release.yml --ref main \
  -f mode=prepare-historical-evidence \
  -f issue="$issue_number" \
  -f release_version="$release_version" \
  -f source_sha="$source_sha" \
  -f run_id="$run_id" \
  -f run_attempt="$run_attempt"
```

Under the existing mainline lock, preparation discovers every owning issue in
managed deployment payloads and validates the complete relevant custody before
posting. It appends only missing lossless v1 representations, preserves original
receipt/report bytes and producer identities, and reuses existing matching IDs.
The distinct current exporter identity and actual new comment IDs are retained
in `compatibility-report.json`. At most 256 new comments are posted per invocation.
Incomplete, conflicting or interrupted preparation exits nonzero with retained
failure evidence; a later explicitly requested invocation rereads and resumes.
No upload, probe, deployment status, artifact download or existing comment change
is part of preparation. It does not authorize a recovery that another gate denies.

The same mode retains an offline integration proof using authenticated saved
General128 operations. It executes the original source's verification-workflow
`recover-upload` command and its latest-production/global-admission consumers
against an explicitly labeled fixture API. All imported project files must match
the original Git blobs. Pure v2 correctly fails for the old reader; prepared v1
recovers exact receipts/reports without Actions artifacts. Fixture IDs are not
native GitHub IDs, and this proof is neither historical full-CI publication nor a
new General128 production acceptance. Native CI and deployed preparation must
both pass this proof before v2 writer activation. Default verification-only mode
uses current readers directly and preserves the original upload identity.

### Proved pre-upload failure disposition

A created GitHub deployment intent is conservative evidence of a possible upload,
even when its statuses are empty. A failed report, absent Pages URL or selected
provider inventory alone cannot clear it. Successful or uncertain uploads still
use the original-producing-run verification-only procedure above.

The separate pre-upload disposition supports one audited normal invocation:
Wrangler4.158.0 project-metadata GET503 under complete source tree
`25653db793a25aaabdcc954410109775cf9cd371`. That tree binds the entrypoint,
transitive application code, workflow recipe, npm lockfile and uploader config.
Both possible project lookup sites in this invocation precede resource writes;
the retained report does not identify which lookup threw. This is a qualified
normal-path conclusion, not a captured remote stack, literal runtime bundle hash
or universal OS/network/provider-inventory proof. Unknown code, output or upload
outcomes fail closed.

An issue-scoped correction may include a reviewed
`config/hosting/preupload-failure.json` request containing the original typed
artifact identity, exact intent ID and already-retained complete ZIP as base64.
Do not request the old artifact again merely to supply these bytes. Normal main
CI's existing publication-evidence job runs `record-preupload-disposition` only
when that operational request exists. It authenticates the wrapper digest and
producing-attempt metadata through Actions, validates safe unique members and the
complete failed report, and appends a typed disposition report through the
existing sealed evidence protocol. The carrier remains failed, with no upload or
verification credit. Original intent, failed reports and archive identities are
never edited or deleted. No provider credential or new GitHub permission is
available to this evidence-recording step.

The authenticated metadata snapshot must fit one existing evidence part and is
written first. If a later evidence POST fails, the trusted recorder revalidates
that snapshot and the original issuer's request, then appends only matching
missing parts under the original issuer. It can resume after temporary artifact
expiry without inventing metadata or relabeling the producer. Unrelated,
conflicting or multiple pending groups fail closed; incomplete proof never
passes upload admission.

The durable proof retains the complete original wrapper and metadata attestation.
It must match the exact request committed at its original trusted-main issuer's
workflow SHA. A later CI producer reuses that original disposition without relabeling it or
requiring an expired temporary artifact. Missing, partial, forged, ambiguous or
conflicting evidence is not acceptance. Recording historical source proof does
not grant admission: the serialized deployment job independently checks the live
owned intent, current statuses and complete/partial upload evidence before the
global guard accepts its disposition. A later upload claim or status on that
original intent rejects the disposition; a different normally verified release
does not. Existing same-source admission and creation guards remain unchanged.

Source/workflow corrections still require normal prepare, a fresh unreserved
version, the published predecessor, full validation, independent review, exact
head CI and candidate inspection. They receive no release-request exemption.
The legitimate correction release may supersede an earlier published-but-unshipped
archive while preserving its tag, asset and bytes; do not claim the superseded
source was accepted production. The correction's own upload and any later
verification-only recovery retain their normal single CI producer and intent.
Already successful verification is idempotent and cannot reorder an older production deployment.
`make hosting-deploy` deliberately fails with these recovery instructions.

For #693 the authenticated terminal record identifies a skipped sole credentialed
upload step at the pinned original workflow. Protected #797 can authorize just
General146 for the exact .145 intent. The read-only publication job verifies both
original deployment rows, both wrappers and the served .144 baseline, then
authenticates its completed checkpoint before the first witness expires. The
serialized deploy job rereads the evidence before creating .146’s own intent.
See the [General145 cancellation procedure](runbooks/693-cancelled-upload.md).

A later protected merge can authorize a durable disposition for the original .145
intent through `config/hosting/preupload-cancellation.json`. The request binds the
original producer and intent, the protected .146 witness, the verified .146
receipt, deployment, and complete observed status pair. The verified success
(24138112312) and preceding in-progress status (24138073897) are pinned together.
Only subsequent workflow-owned inactive statuses with newer IDs may follow. The
request’s introducing main commit identifies the authorized recorder. Preserve this request in later releases.

On that merge's main push, the read-only publication build checks the owner merge,
protected tip, original execution and deployment histories. It authenticates the
live .146 checkpoint against the durable witness and checks the independent .146
upload and both strict probes. The .146 checkpoint expires December 14, 2026 at
08:32:03 UTC. If first authentication loses this witness, hold delivery for a
separately reviewed evidence decision.

The publication-evidence job verifies the original successful authentication step
before appending a sealed v1 failed operation to #693. Its issuer identifies the
correcting workflow and its subject remains the original .145 publication. An
interrupted append can resume the same authenticated issuer's exact prefix.
With zero durable parts, a failed-jobs-only retry lacking its own successful
publication authentication stops. A full attempt can authenticate again only
while the introducing merge remains the protected tip and the live checkpoint
is available. Missing either condition holds delivery for separate review.
A complete seal can be reused after artifact expiry. Each subsequent serialized
admission checks the issuer, durable evidence, original attempt, both original
rows and status histories, and the accepted successor. The other managed intents,
same-source guard and ordinary release selection still apply. Loss of required
custody or conflicting evidence holds delivery. For both sources, every scoped
comment in each completed representation must belong to its envelope or be
reachable by ID from its seal.

The serialized deploy job has a finite 20-minute cap. During .145 the previous
ten-minute cap expired 2m57s after intent creation began at 7m03s. Deployment
of .146 took 11m18s,
including 3m11s creating its intent. The .147 job reached that step at 8m16s
with 1m44s left and stopped seven seconds later at the second of 130 managed rows. This cap
allows more time for ordinary admission. Follow up by measuring the full linear
scan and repeated issue reads as history grows. Hosted runtime remains unmeasured
for the corrective release.

## Software history

The pinned local git-cliff generates the bundled software history from the request's explicit
previous-release SHA through the exact candidate SHA using its declared version and timestamp.
Tags cannot change that section. `CHANGELOG.md` is a generated release index retaining manual
history through `2026-general.9`; publication needs no second changelog commit.

## Historical post-tag release lineage

The historical publication sequence through `2026-general.9` created two intentional commit
identities: the published archive is bound to `release_candidate_sha`, and a production handoff
rebuilds from a later `production_candidate_sha` after a changelog commit. The following verifier preserves
that existing two-revision contract and remains available when inspecting those archives. New
request-driven publication uses one merged source revision for the tag, archive, staged bundle,
and deployment; it requires no post-tag changelog commit. For a historical two-revision handoff,
verify the narrow boundary before handing the production bundle to `hosting stage`:

<!-- runbook-command:verify-lineage -->
```bash
uv run election-guide release verify-lineage \
  dist/downloaded/seattle-election-guide-2026-general.10.zip \
  dist/reproducibility-a/bundle \
  "$release_candidate_sha" \
  "$production_candidate_sha" \
  > dist/release-lineage-report.json
```

Both identities must be full Git commit IDs in the current repository, and the release candidate
must be an ancestor of the distinct production candidate. The command independently verifies each
bundle, including its exact declared file set and every manifest hash, before comparing anything.
Within each bundle, timestamp identities must agree as timezone-aware instants. The builder emits
both `Z` and `+00:00` for UTC; these spellings are equivalent. Different instants, missing timezones,
and malformed timestamps are rejected, including in consensus rows and the release notes.
It then requires the same election, release, source panel and registry, canonical dataset,
source-decision snapshots, scoring input, and deterministic release content.

Only these schema-owned commit-bound values are normalized: the release-status commit and build
time; consensus computation times; publication, validation, provenance, and build-manifest commit
or time fields; the consensus and artifact hashes directly derived from those fields; the two
corresponding release-note lines; the rendered guide's commit link, commit label, and site-updated
date; and the release-manifest time and directly derived artifact hashes. The report lists every
normalized path. A new field is not normalized implicitly, so adding commit-bound provenance
requires an explicit allowlist change and review. The two declared screenshots are verified as
present but remain outside cross-build byte comparison under the existing schema 1.2/1.3 contract.

The canonical JSON report exits with status 1 and records `result: fail` for invalid identity,
ancestry, bundle integrity, or content drift. Preserve it for #450 and the #440 closeout evidence.
This command verifies the general release bundle only; complete two-election route and deployment-
manifest composition remains the separate `hosting verify` gate.


## Historical capability admission (#723)

A reviewed historical geographic supplement is a separate election-specific input,
not a replacement immutable election release or result correction. Source1.2
requires full offline evidence/custody/membership admission and deployment3.1
provenance in addition to the existing authenticated archive/current-presentation
checks. Primary11 retains its original ZIP, VM, inventory, results and pins.
Current controls/defaults and the direct-only August capability require the normal
current-head gate, reproducibility, staged/strict verification, authenticated
Updates comparison and native selection acceptance. Supplement retrieval or dataset
publication dates never become election/count/check clocks. The original historical
archive remains independently readable and verifiable under its original schema.

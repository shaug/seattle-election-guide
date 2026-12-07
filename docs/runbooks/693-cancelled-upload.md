# Review procedure for the General145 cancellation

**Draft • hold closed • Refs #693.** General145 was published. Its original
deploy job skipped the only production uploader. The last evidenced production
release is General144. Scott Haug authorized preparation and review. The
General146 declaration in this draft proposes a successor. Merging that
declaration requests normal publication and promotion. Keep the draft unmerged
while any condition below is open. [Certified results PR](https://github.com/shaug/seattle-election-guide/pull/796) · [Source job](https://github.com/shaug/seattle-election-guide/actions/runs/47675790447/job/146174960550)

## Approval available on this repository

The owner `shaug` (GitHub user 52272) authored #797 and is its sole repository
collaborator. The main branch requires a strict `check` and zero approving
reviews. Production permits only the main branch and has no required reviewer.
The existing verify-release dispatch authenticates its caller, but has no
cancellation mode. The typed decisions below travel through the public PR and
are enforced by the required check and again by protected main CI. A draft,
chat statement, agent login or otherwise green CI run supplies no decision.

The owner has registered Ed25519 signing key 1241342, fingerprint
`SHA256:aFGFLmmCanLJRaIOGCXJ7H4ace0PkMoTLX2LqrWfWEQ`. Registration establishes the
public key. The owner must actually control the signing operation independently
of the author and collector. Keep the hold if this custody cannot be established.
One independent human with existing official audit reads can supply the factual
review. Their GitHub user ID must differ from that of the PR author. They need
no repository write role. The owner separately names that reviewer and signs
the two exact mandates. Nobody acting on the shared author login can substitute
their own observation. The protected read-only publication job is the recorder.

## Source witness

| Subject | Required authenticated observation |
| --- | --- |
| Repository and original execution | shaug/seattle-election-guide, repository 1306017740, main push to source and workflow SHA `6611026767adcad8e146c6d9e8596bc29cedb4f0`. CI workflow 316339791, path `.github/workflows/ci.yml`, run 47675790447, latest attempt 2, deploy job 146174960550. Check the original tree and workflow blob pins in the inspector. |
| Credential route | Reconcile all 23 terminal step numbers, names, order and conclusions with the pinned job. Step 17, owned intent creation, was cancelled. Step 18, the sole provider credential binding and upload invocation, was skipped. Step 19 preserved the upload artifact. |
| Managed row | Full paginated original-source production listing has exactly two rows. Deployment 8329819908 matches the bot, SHA and complete managed publication payload. Its complete status history is empty. |
| Native Actions row | Deployment 8329693212 matches the GitHub Actions app, creator, main ref and empty payload. Four original statuses in chronological order are waiting, queued, in progress and error. Every status targets and logs to the original job. Match both complete row objects and all ordered status objects against the independently retrieved pins. |
| Promotion artifact | ID 16000325983, name `promotion-47675790447-2`, 7,912,117 bytes, observed expiry December 13 at 17:23:04 UTC. The original bot publication binds the entire promotion reference. |
| Upload artifact | ID 16000317733, name `upload-47675790447-2`, 169 bytes, observed expiry December 13 at 17:33:55 UTC. The authenticated ZIP contains the single regular file `deployment.json` naming managed row 8329819908. |
| Canonical archive | General145 release 471384225, asset 841853129. Verify the public release, peeled tag, producer and complete archive size and SHA-256 against the original durable publication. Preserve the exact archive bytes. |

Use authenticated complete listings and single-ID metadata for both artifacts.
Bind SHA-256, byte length, producer, attempt interval and exact expiry to the
retained wrapper bytes. Require live availability at first capture. The
read-only `release automation inspect-preupload-cancellation` command takes
`--wrapper` and `--promotion-wrapper` for the retained ZIPs. It checks the
original GitHub observation, both complete wrappers and the earlier deadline.
Its terminal text has no standing as an issuer. It has no caller in CI.
The protected publication build has the necessary deployment and artifact
reads. The subsequent publication-evidence job only reads its authenticated
checkpoint and attaches a compact copy to the successor's own publication.

## One reviewer and two owner decisions

1. Check out the exact #797 head against the original main above. Inspect its
   candidate-review notes, validation and both screenshots. Compare all 52 race
   records, all provenance and existing Updates with the original canonical
   archive. Verify the reconciled Position 4 and both certification dates.
2. Independently read the intended account's official Pages audit surface and
   the served .144 manifest. For December 6 UTC query the Pages product, ascending
   order, limit 50, from 08:17:30 to 08:20:30 and from 17:15 to 17:36. Exhaust
   pagination in both windows. Verify the successful deployment collection POST
   at 08:18:37.050 and the exact-project incident result. Retain the account,
   read authority, timestamps, filters, page counts, endpoint semantics and
   coverage limits privately. The retained inventory covered 20 of 344
   deployments. The scoped audit can corroborate what the original job did.
   It cannot rule out deletion, ingestion delay or unlogged actions.
3. The independent reader generates the exact statement below. After personally
   verifying every assertion, they can post its exact bytes as a comment on
   #797 from their own account. A changed head requires another decision.
   Keep private provider records off the PR.

```bash
head_sha=$(git rev-parse HEAD)
uv run election-guide release automation cancellation-review --head "$head_sha" > review.txt
```

4. The owner independently verifies the reader's identity, existing read
   authority and privately retained evidence. Verify the public key pin with
   the following read-only commands. Use a private temporary directory outside
   the checkout for the review and signature files.

```bash
gh api users/shaug/ssh_signing_keys --jq '.[] | select(.id == 1241342) | .key' > owner.pub
ssh-keygen -lf owner.pub
```

   For an authorized decision, the owner uses the immutable review comment ID
   and numeric reviewer ID from GitHub. The first purpose grants the protected
   recorder evidence-only authority. The second independently authorizes the
   exact successor only after the timely seal and the ordinary gates. Both
   bind the PR head, tree, declaration digest, predecessor, original job,
   audit scope, reviewer and comment. These are manual owner operations on the
   owner's existing trusted signing device. A worker must never sign for them.

```bash
for purpose in seg-693-evidence-v1 seg-693-successor-v1; do
  uv run election-guide release automation cancellation-review --head "$head_sha" \
    --reviewer-id "$reviewer_id" --review-id "$review_id" --purpose "$purpose" > "$purpose.json"
  ssh-keygen -Y sign -f "$owner_signing_key" -n "$purpose" "$purpose.json"
done
{
  echo 'SEG-693 owner decision v1'
  jq -n --argjson reviewer_id "$reviewer_id" --argjson review_id "$review_id" \
    --rawfile capture_signature seg-693-evidence-v1.json.sig \
    --rawfile successor_signature seg-693-successor-v1.json.sig \
    '{reviewer_id:$reviewer_id,review_id:$review_id,capture_signature:$capture_signature,successor_signature:$successor_signature}'
} > owner-decision.txt
```

   The owner can post that file as one unedited #797 comment. The normal
   authenticated reader can reproduce both checks from the exact checkout
   with the command below. Re-run the PR check on that same head through
   normal review. A deleted decision, edit, conflicting matching comment or
   removed public signing key stops the handoff. To withdraw while retaining
   a history, the reader or owner can post another comment beginning with
   their respective decision heading. No new key, secret or permission is needed.

```bash
uv run election-guide release automation cancellation-review --head "$head_sha" --purpose verify
```

## Protected execution and acceptance

The required publication lane preserves the candidate-review artifact before
checking the human decisions. Only the first main push of the ordinary #797
squash, directly atop General145, can capture evidence. The reviewed head and
merged source must have the same Git tree. Dispatch, rerun, fork, changed
request, different source or changed main stops the handoff.

Before publication, the credential-free recorder independently downloads both
original wrappers and the canonical .145 asset. It checks the source, job,
all 23 steps, both complete rows and histories, original publication, peeled tag,
live metadata and exact bytes. Its immutable Actions artifact contains the three
public archives, authenticated GitHub observation, scoped signed decision and a
member digest manifest. Private account logs stay with the independent reader.
Protected CI passes the artifact ID and wrapper digest through job outputs and
reads back every member. GitHub's creation and update times must both precede
**December 13, 2026 at 17:23:04 UTC**. A partial capture cannot start publication.

The original deploy job ran from 17:23:54 to 17:33:57 UTC against a ten-minute
limit. The checkpoint-bearing successor job gets twenty minutes for the ordinary
checks, readback and upload under the same lock.

The normal .146 publication retains the compact manifest, signed human decisions,
source witness, original intent wrapper and checkpoint reference in its existing
sealed evidence protocol. General145's publication and deployment rows remain
intact. The complete checkpoint follows the repository's seven-day Actions
retention. While held, retain the exact complete checkpoint privately and
verify its SHA-256 against the durable reference. It only works for the same
original successor push while that independently retrievable checkpoint exists.
A local copy, expired checkpoint or later run cannot release the hold.

Immediately before creating the .146 owned intent, the existing serialized
deploy job revalidates both live human decisions and their signatures, the
complete matching .146 publication report, original latest attempt and job,
both original deployment rows and histories, all complete and partial source
evidence and every unrelated intent. It still requires ordinary selection,
switch, Updates, published releases, same-source exclusion and promotion.
The exception applies only to the original .145 row for that .146 publication.
Later releases get no standing exception from this request.

Use only the successor's own normal uploader, durable receipt and both strict
production probes. Independently reconcile the live manifest, canonical archive,
all certified results and public presentation before resolving #693. General145
remains published and unshipped. The original GET-503 procedure and
verification-only recovery keep their separate prerequisites.
[Precedent #757](https://github.com/shaug/seattle-election-guide/issues/757)

## Stop and rollback

Before integration, withdraw either decision to keep admission closed. An
interruption before a complete timely checkpoint, a failed or uncertain new
upload, or changed source or custody requires a fresh incident decision.
Preserve all records. If actual upload evidence appears, evaluate the producing
run's supported verification-only route. Rollback requires its own reviewed
release decision.

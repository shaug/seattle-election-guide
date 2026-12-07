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
Scott can be the single human reviewer using that independently controlled
key and his existing audit reads. He signs the scoped first-hand finding and
evidence-only mandate, then a separate exact-successor decision. Root must
independently verify actual signing custody and access to the scoped private
record before delivery. The protected read-only publication job captures its
own GitHub evidence. A shared author login alone cannot produce this receipt.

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
3. The human reviewer retains the exact scoped observation in independently
   retrievable, access-controlled storage. Record its immutable version, actual
   collection time, query coverage and limitations. Compute its SHA-256. Permit
   the integrator to reproduce the hash privately. The public decision binds
   these bytes by digest and carries the actual review time. It does not make
   the private observation a provider-signed export. Generate the expected
   factual statement on the exact reviewed checkout.

```bash
head_sha=$(git rev-parse HEAD)
uv run election-guide release automation cancellation-review --head "$head_sha"
gh api users/shaug/ssh_signing_keys --jq '.[] | select(.id == 1241342) | .key' > "$private_dir/owner.pub"
ssh-keygen -lf "$private_dir/owner.pub"
```

4. Only after verifying every assertion, the owner can use the existing
   independently controlled signing device for the two decisions. The first
   grants evidence-only authority and explicitly attests to the review and
   signing custody. The second authorizes the exact successor after a timely
   seal and all ordinary gates. Each signature binds the same observation
   digest, actual review time, PR head, tree, declaration, predecessor, original
   job and audit scope. Set `reviewed_at` to the actual UTC time ending in
   `Z`; set `review_sha256` to the lowercase digest of the retained record.
   Keep all generated files outside the checkout. These commands require the
   authorized human's signing device. An author worker must never run them.

```bash
for purpose in seg-693-evidence-v1 seg-693-successor-v1; do
  uv run election-guide release automation cancellation-review --head "$head_sha" \
    --reviewed-at "$reviewed_at" --review-sha256 "$review_sha256" --purpose "$purpose" \
    > "$private_dir/$purpose.json"
  ssh-keygen -Y sign -f "$owner_signing_key" -n "$purpose" "$private_dir/$purpose.json"
done
{
  echo 'SEG-693 owner decision v1'
  jq -n --arg reviewed_at "$reviewed_at" --arg review_sha256 "$review_sha256" \
    --rawfile capture_signature "$private_dir/seg-693-evidence-v1.json.sig" \
    --rawfile successor_signature "$private_dir/seg-693-successor-v1.json.sig" \
    '{reviewed_at:$reviewed_at,review_sha256:$review_sha256,capture_signature:$capture_signature,successor_signature:$successor_signature}'
} > "$private_dir/owner-decision.txt"
```

   The owner can post the exact file as one unedited #797 comment. One reviewer
   can reproduce verification of both signatures, current key registration and
   the exact checkout using the command below. Re-run the required PR check
   on that same head. Deletion, edit, a conflicting owner decision, or key
   removal stops admission. The owner can withdraw while preserving history
   by posting another comment beginning with the same decision heading.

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
reads back every member. The trusted runner must finish readback before expiry. Its successful step's
GitHub completion time and the artifact's creation and update times must precede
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

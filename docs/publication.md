# Publication: authenticate, ingest and activate

**Owner:** publication team. Deploy the API and any asynchronous workers as one responsibility with separate credentials from Consumption. Protected CI authenticates with a short-lived service token. Verify issuer, audience, expiry and project/version/action grants on every operation, including status reads. Operators register the RTD project and its allowed versions before issuing grants; project contacts are traced externally, not recorded in the catalog. An uploader need not be an activator; only the protected host pipeline can attest that a build is live.

### RTD upload token exchange

RTD does not provide a signed build identity. Authenticate the **project** with its bootstrap secret over HTTPS; accept that credential only at the exchange endpoint. Map it to a registered project and its allowed versions on the server. RTD environment variables and build IDs are lookup keys, not credentials. Independently check the RTD build and version records: the build must belong to that project and version, not be a PR preview, and the target must be active, visible and public. Deny issuance if eligibility cannot be established. These checks do not prove which process made the request: all builds receiving the secret must be trusted.

Issue a Publication-only token with a ten-minute lifetime, bound to the project, version, build and manifest digest. Permit only Begin/resume, upload of declared batches, seal/verify and status for that release. Never grant host confirmation, activation, Juju actions or OpenSearch access. Check expiry, scope and the project's current grant on each operation. On expiry, repeat the exchange and eligibility checks for the same manifest; do not create another release or extend a revoked grant. Exchange itself never changes release visibility or deletion state.

### RTD hosting confirmation

The upload manifest declares the version's canonical URL base from Sphinx's `html_baseurl`. At Begin, compare the normalized HTTPS origin and full base path with the documentation URL independently obtained from RTD's version detail for the authorized project and version. Reject a missing, invalid or mismatched base before fetching anything from it. Store the validated base with the release and accept only chunk URLs within that origin and path.

When Publication has a verified candidate, a trusted runner outside Sphinx rechecks RTD visibility and the version URL, then reads the build marker at a fixed path under the release's validated base. Reject redirects outside that base. Only a marker matching the verified manifest confirms that RTD is serving this build; a successful RTD build or an HTTP 200 alone does not. The runner can retry pending candidates after deployment; it needs no per-project callback script.

Only the runner has the host-confirmation grant. Submit the confirmation with the expected version generation; missing or stale evidence leaves the candidate inactive. Report visibility changes to operators; no RTD event, failed lookup or skipped build queues a version for deletion.

| Operation | Required behavior |
|---|---|
| Begin | Validate manifest and quotas. Reserve one release/index in PostgreSQL. Same release ID and digest returns existing status; conflicting digest is rejected. |
| Upload batch | Accept only declared IDs and digests. Validate schema, canonical URLs, size and chunk uniqueness. Upsert by deterministic ID; inspect every bulk-item result before recording receipt. Retry identical bytes after timeout. |
| Seal and verify | Close admission and drain in-flight writes, check complete receipts and unique IDs/counts, block writes, refresh and verify searchable count. Mark verified only on success; never reopen a sealed release. |
| Activate | Require verified release, matching host confirmation and expected version generation. Lock version, check retirement and update pointer, generation and audit record together. Stale events conflict; exact replay returns recorded outcome. |
| Inspect | Distinguish queued for deletion, deletion cancelled and awaiting publication, active, and purged. Cancelling deletion does not set an active release pointer. |

### Operator-only version cleanup

Expose Juju actions on the **deployed publisher charm**, not HTTP endpoints. Only operators with action access to that Juju model/application may invoke them; browser, upload and host-confirmation identities cannot. Both actions take a `target` parameter of the form `<project>/<version>` and affect only that version.

| Action | Effect |
|---|---|
| `remove <project>/<version>` | Under the version lock, disable search immediately, retain the active release reference for recovery, increment the generation and enqueue deletion no earlier than seven days from removal. Return the deadline. Repeating the action does not reset the clock. |
| `restore <project>/<version>` | Under the same lock, cancel pending deletion and re-enable the retained verified release after confirming that its matching public pages are still live. Increment the generation so old events remain stale. An already restored version is a no-op. If the release cannot be verified, report the failure without exposing it. |

**Automatic cancellation on rebuild.** At Begin, check that the authenticated manifest is for an eligible RTD build of the queued project/version and that RTD records its creation *after* the latest removal. A late upload, a replay, a reindex of an old build or an `external` preview does not qualify. If freshness cannot be verified, leave the queue unchanged. Under the version lock, recheck the removal generation and pending entry, cancel it, and reserve the new candidate against the updated generation in one transaction. Record the build identity and cancellation reason. A replay returns the original outcome without cancelling a subsequent removal.

The version remains out of search until normal verification and live-host confirmation succeed. If publication stalls or fails, report it as inactive, not queued; do not silently restart the deletion clock. After seven days a maintenance worker may claim a still-pending entry for [physical deletion](opensearch.md). A rebuild or restore cannot cancel a purge already claimed under the same lock. After deletion a fresh verified publication is required. Persist and audit the target, actor, transition, deadline and outcome.

```mermaid
sequenceDiagram
    participant CI as Protected CI
    participant P as Publication
    participant D as PostgreSQL
    participant O as OpenSearch
    CI->>P: Begin or resume release with token
    P->>D: Reserve release and expected generation
    loop Declared batches
        CI->>P: Batch ID, digest and chunks
        P->>O: Write validated chunks to private candidate
        O-->>P: Per-item outcomes
        P->>D: Record completed batch only on success
    end
    P->>O: Seal, refresh and verify immutable candidate
    P->>D: Record verified status
    CI->>P: Confirm live host release
    P->>D: Compare generation and commit active pointer plus history
    D-->>P: Committed or conflict
    P-->>CI: Operation status
```

Do not hold a database transaction open across an OpenSearch write. A crash between write and receipt is recovered by replaying the same batch; a lost activation response is recovered by inspecting the operation ID, not blindly advancing the generation. On uncertain verification leave the candidate invisible. Reject a stale activation after retirement even if its old token or batch receipts are still valid.

API reference (current status and OpenAPI spec): [Publication API](publication-api.md)
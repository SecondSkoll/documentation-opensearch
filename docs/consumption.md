# Consumption: answer searches, never publish

**Owner:** reader API team. Deploy a public HTTPS endpoint independently of Publication. It accepts a text query, a registered calling project and the scope sent by the [Sphinx search page](sphinx.md), with bounded page size. Return ranked title, plain-text snippet, canonical URL, project and version. Never accept raw search DSL, index names or wildcard expressions from callers.

```mermaid
sequenceDiagram
    participant B as Browser on documentation site
    participant C as Consumption
    participant D as PostgreSQL read view
    participant O as OpenSearch
    B->>C: Search text, project, version, scope and Origin
    C->>C: Check Origin against deployment allowlist
    C->>D: Resolve requested IDs to active releases in one snapshot if allowed
    alt Unapproved origin or invalid request
        C-->>B: Deny without searching
    else Approved and active releases exist
        C->>O: Bounded query against exact catalog-selected indices
        O-->>C: Ranked chunks
        C-->>B: Results with approved origin header
    else Approved but no active releases
        C-->>B: Empty result set
    end
```

If scope is omitted or set to `version`, require the page's project and version and query only the active release for that pair. Reject a missing or unregistered pair; if the pair is registered but has no active release, return no results. Never fall back to a broader search.

Wider scopes are explicit. `project` includes all active versions of the calling project. Apply the following global rules whether the selector comes from a project's `docs_search_scope`, an entry in its selector list, or a [dedicated global search page](sphinx.md#add-dedicated-global-search-pages). All use the same endpoint, origin checks and catalog snapshot:

- `global`: select one default per public project, using the bare-project rule below. Skip projects with no eligible default; do not substitute all their versions.
- `global:all`: select every active public version of every project, including active versions with non-semantic slugs, even if their project has no default.

A bounded, nonempty list can combine global and project selectors. Recognize the reserved `global` and `global:all` entries before interpreting project IDs. For example, `["global", "sdk:all"]` includes each project's default plus every active public version of `sdk`. Resolve the project selectors as follows:

- `<project>`: use that project's `stable` version if active; otherwise choose its highest available version by semantic version precedence, not text order or build date (`2.10.0` outranks `2.9.0`). If neither exists, that project contributes no results.
- `<project>:<version>`: match the exact registered RTD version slug. If it has no active release, contribute no results; never substitute the project's default.
- `<project>:all`: include all active public versions of that project. `all` is reserved in this position; it never means all projects.

Reject unknown project IDs, unregistered explicit versions and malformed selectors. Combine the matching releases without duplicates and enforce index fan-out limits on the combined targets. Treat scope as a preference, not proof of authorization.

Configure a static domain allowlist on the Consumption charm, shared across projects and scopes. Example `search-origin-domains`: `canonical.com,ubuntu.com,snapcraft.io`. Each entry permits HTTPS on the default port for the apex and its subdomains. Parse a single valid `Origin`, normalize the hostname, then require equality with an entry or a suffix of `.` plus that entry. Thus `https://docs.ubuntu.com` matches; `https://notubuntu.com` and `https://ubuntu.com.example.org` do not. Reject missing, `null`, malformed or unlisted origins, HTTP and non-default ports on both preflight and actual requests. An empty list permits none. Return `Vary: Origin` and echo only the accepted origin, never `*`. No project origin records or shared result cache are needed. CORS is not caller authentication: see [security and open decisions](security-and-decisions.md).

Use a read-only database account and search-only OpenSearch role restricted to the documentation namespace. Take index targets only from the approved view; never substitute a wildcard for an empty list. Disable partial-success responses: a missing active index, catalog outage, timeout or shard failure is an unavailable response, not zero hits. Cap query cost, concurrent searches, result count and duration; do not return raw backend diagnostics.

API reference (current status and OpenAPI spec): [Consumption API](consumption-api.md)
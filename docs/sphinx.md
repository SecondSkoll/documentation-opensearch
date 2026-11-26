# Sphinx: produce the corpus and replace project search

**Owner:** extension maintainers ship a versioned extension; project maintainers pin it in their Read the Docs (RTD) build. The extension handles build-side staging; no project-specific upload script or RTD post-build command is required.

### Opt in to RTD staging

All projects use one shared Publication base URL, expected to be `https://search.canonical.com`. The extension supplies this URL; projects opt in to uploads without setting an endpoint in `conf.py`.

Example proposed extension settings in `conf.py` (not RTD settings):

```python
docs_search_publish = True  # Opt in to authenticated RTD uploads; default is False.
docs_search_scope = "version"  # Optional; omitting it searches this project and version.
```

1. When publishing is enabled, read the version slug directly from `READTHEDOCS_VERSION` in the [RTD build environment](https://docs.readthedocs.com/platform/stable/reference/environment-variables.html); do not configure or infer a second slug. If `READTHEDOCS_VERSION_TYPE` is `external` (a PR preview), skip before reading credentials or making any upload request. Only proceed for RTD HTML builds with a nonempty slug and a `branch` or `tag` type. Local builds and missing or unknown metadata never upload.
2. Before upload, check the [RTD version detail](https://docs.readthedocs.com/platform/stable/api/v3.html#version-detail) for that project and slug: require `active: true`, `hidden: false` and public documentation. A matching name alone does not imply visibility. If metadata is unavailable, report that staging could not be verified and do not upload.
3. At successful HTML `build-finished`, write a unique build marker into the HTML output and bind it to the chunk manifest. Just before upload, exchange the project's private RTD variable `DOCS_SEARCH_BOOTSTRAP_SECRET` at the shared Publication service for a [short-lived staging token](publication.md#rtd-upload-token-exchange). Use the token, not the bootstrap secret, to send the manifest and batches. If it expires, repeat the exchange for the same build and digest and resume the upload. Keep the token in memory; neither credential belongs in `conf.py`, logs or build artifacts. If exchange fails, report the staging failure without uploading. The hook never calls Activate.

For each eligible upload, read Sphinx's resolved `html_baseurl` from `conf.py`. It must be the absolute HTTPS base for **this version**, including any language and version path (for example, `https://docs.example.org/en/2.1/`). Use it to construct canonical chunk links and include it in the manifest covered by the digest. If it is missing or invalid, report a staging error; do not guess a URL or substitute the shared Publication endpoint.

### Configure the reader's search scope

Set `docs_search_scope` in the site's `conf.py`. The proposed extension accepts:

| `conf.py` example | What the search page requests |
|---|---|
| `docs_search_scope = "version"` (default) | Only the active release of the page's own project and version |
| `docs_search_scope = "project"` | All active versions of the page's project |
| `docs_search_scope = ["manual", "sdk"]` | One default version per project: `stable` if active, otherwise the highest active semantic version |
| `docs_search_scope = ["manual", "sdk:2.1", "cli:all"]` | The default version of `manual`, exactly version `2.1` of `sdk`, and every active public version of `cli` |
| `docs_search_scope = ["global", "sdk:2.1"]` | Every project's default version plus `sdk:2.1`, without duplicate releases |
| `docs_search_scope = "global"` | The default active public version of each project, using the same rule as a bare project selector |
| `docs_search_scope = "global:all"` | Every active public version of every project |

List entries may be mixed, even in a single-entry list. `all` is reserved after the colon; it is not a version name. Reject an empty list or malformed entries such as `sdk:` at build time. Embed the selectors in the generated HTML rather than resolving them during the build: the [Consumption API](consumption.md) selects active public versions when the reader searches. The configured scope is a reader preference, not an access restriction or a group record in the catalog.

The same global selectors work on an ordinary project search page and on a dedicated global page. In `conf.py`, `"global"` and `["global"]` are equivalent, as are `"global:all"` and `["global:all"]`. No dedicated page is required. In a list, `global` and `global:all` are reserved selectors, not project IDs.

### Add dedicated global search pages

To offer global search without changing the ordinary search page, set `docs_search_global_pages` in `conf.py` to one Sphinx document name (`"find-docs"`) or a list (`["find-docs", "support/search"]`). Use existing document names relative to the source root, without file extensions; reject unknown names at build time. When unset or empty, no pages are designated.

On each named page, render the shared search form and results with **Default versions** (`global`) initially selected and **All versions** (`global:all`) as an explicit choice. This page-specific default takes precedence over `docs_search_scope` only on the named pages. Elsewhere the existing scope rules apply. Do not index the injected search controls or results as documentation content.

```mermaid
sequenceDiagram
    participant CI as Read the Docs
    participant S as Sphinx extension
    participant H as Documentation host
    participant P as Publication API
    participant R as Trusted RTD hosting runner
    CI->>S: Build HTML for this project and version
    S->>S: Generate search page, build marker and matching chunks
    opt Eligible RTD build with publishing enabled
        S->>P: Exchange project bootstrap secret
        P-->>S: Build-scoped staging token
        S->>P: Upload manifest and chunks using token
        P-->>S: Verification result
    end
    S-->>CI: Build result
    opt Successful build
        CI->>H: Deploy HTML and build marker
    end
    opt Verified candidate awaiting activation
        R->>CI: Check RTD version visibility
        R->>H: Read marker under the validated release base
        H-->>R: Served build marker
        opt Public, visible version and matching live marker
            R->>P: Confirm live release using separate identity
        end
    end
```

Replace the project's search page/form so searches go to Consumption, not the local Sphinx index. Provide keyboard-accessible input, scope selector, result links, an empty state and a distinct unavailable state. Ship only public routing metadata to the browser. Render titles and snippets as text. No page sends data to Publication or OpenSearch.

After a successful HTML build, emit a full snapshot of the project version, not a diff. Extract visible documentation sections; exclude navigation, generated search pages, drafts and non-public content. Give each chunk a stable ID within the release, canonical page URL with optional anchor, page/section title and plain text. Use deterministic ordering and encoding so retries of the same artifact have identical hashes. The manifest binds project, version, build ID, format version, expected batch digests and total unique chunk count. Deletions take effect naturally when the replacement snapshot activates. Fail the publishing job on incompatible format, unexpected empty output or verification failure; keep the version's previous active release searchable.
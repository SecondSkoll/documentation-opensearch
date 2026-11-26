# Engineering brief: build once, publish explicitly

A Sphinx build should produce two outputs: pages for the documentation host and a complete set of search chunks. Neither building pages nor uploading chunks individually will makes a release searchable. Publication must verify the chunks in OpenSearch and receive an authenticated confirmation that the matching pages are live.

```mermaid
flowchart LR
    S[Sphinx on Read the Docs] -->|HTML and build marker| H[Read the Docs hosting]
    S -->|chunks over authenticated HTTPS| P[Publication]
    H -->|release confirmation via protected pipeline| P
    P -->|stage and verify| O[Private OpenSearch]
    P -->|commit active release| D[(PostgreSQL catalog)]
    H -->|serve page| B[Reader]
    B -->|search from approved origin| C[Consumption]
    C -->|read active routing view| D
    C -->|query selected releases| O
```

## Components and their roles in the search workflow

| Component | Function in the workflow |
|---|---|
| Project and version registry | Records participating versions. Each release carries its validated canonical URL base from the build's `html_baseurl`. The API uses the catalog to find active releases, not to choose a site's search scope or approve browser origins. |
| Sphinx extension | Produces searchable text and canonical URLs. Reads the site's search scope from `conf.py` and embeds it in the search page with the project and version IDs. |
| Read the Docs hosting integration | The extension reads the slug from `READTHEDOCS_VERSION` and skips uploads when `READTHEDOCS_VERSION_TYPE` is `external` (PR previews). Only active, visible, public versions qualify. After deployment a trusted runner checks the served build marker. |
| External documentation host | Serves the HTML and is the destination of search-result links. The search service does not host a copy of the site. |
| Staging writer | Loads the build’s search artifact into a fresh OpenSearch index and verifies the document count. The index remains outside reader searches. |
| Publisher | After host confirmation, updates the version, project and global search aliases together. On retirement, removes the affected indices from those aliases without deleting data. |
| Release journal | Records which host release matches each index, which index is protected for rollback and when a version was withdrawn. A retirement record prevents a delayed build from restoring withdrawn results. |
| Shared search API | Runs as one charmed service on PS7. Validates the requested scope, resolves it to active releases and returns ranked links using read-only OpenSearch access. |
| Charmed OpenSearch cluster | Stores versioned indices on machines and ranks matching documents. Aliases give the API stable names for searching published indices as releases change. |
| Maintenance tool | After the retention period, checks ownership, alias membership and rollback protection before deleting eligible indices to reclaim storage. |

Solid arrows show reader traffic. Dashed arrows show how authorized teams change what can be found. The public API has no indexing or deletion authority.

```mermaid
flowchart LR
    browser[Reader browser] -->|fetch pages| host[External documentation host]
    browser -->|search via HTTPS| api[Shared search API on PS7]
    api -->|read published aliases| os[Charmed OpenSearch on machines]
    pipeline[Read the Docs build and hosting] -.->|deploy or withdraw pages| host
    pipeline -.->|eligible build artifact| publisher[Publication and trusted RTD runner]
    publisher -.->|check live build marker| host
    publisher -.->|record release or retirement| registry[Registry and release journal]
    publisher -.->|stage indices and change aliases| os
    registry -.->|active releases| api
    ops[Juju operator] -.->|remove or restore version| publisher
    registry -.->|retention and ownership records| cleanup[Coordinated maintenance]
    cleanup -.->|delete verified eligible indices| os
```

## Project lifecycle

1. **Onboard.** Register the RTD project and its allowed versions, then configure the extension in [`conf.py`](docs/sphinx.md). Each upload supplies the version's canonical base from `html_baseurl`; it is not entered during registration. Operators configure a static search-origin allowlist on Consumption, for example `canonical.com`, `ubuntu.com`, `snapcraft.io` and their subdomains. This list is shared across projects. The platform grants scoped staging access; no OpenSearch credentials go into the pages.
2. **Publish or update a version.** From the same successful build, the host takes the HTML and the staging path takes the matching search artifact. The runner checks the load in a fresh index that readers cannot see. When the host confirms that the identified release is live, the publisher makes it visible to version, project and global search together. A build alone is not permission to publish. If confirmation is missing, operators see an incomplete release rather than a false success. Content can briefly be newer than search; rollback likewise requires confirmation that the host restored the matching pages first.
3. **Answer a query.** By default, a search from `manual/2.1` returns results only from `manual/2.1`. A site can broaden ordinary search with [project selectors](docs/sphinx.md) or designate one or more [global search pages](docs/sphinx.md#add-dedicated-global-search-pages). Those pages initially search each project's default version (`global`): active public `stable`, otherwise its highest active public semantic version. Readers can explicitly include every active public version of every project (`global:all`). The API resolves scope at query time. A backend error is reported as an error, not “no results.”
4. **Remove a version or cancel its deletion.** An operator runs `remove <project>/<version>` on the deployed publisher to hide that version from search and queue it for deletion after seven days. While deletion is pending, a new eligible RTD build of the same project and version automatically cancels the queue entry when Publication accepts its manifest. This does not restore old results: the version becomes searchable only after the new release is verified and confirmed live. Alternatively, an operator can run `restore <project>/<version>` to return the retained, verified live release to search without rebuilding.
5. **Reclaim storage.** After the week expires, maintenance may delete only indices for the queued version after checking ownership, active references and rollback protections. Operators can distinguish disabled and queued, restored, and purged versions. See the [publisher action contract](docs/publication.md).




# Keeping documentation search safe

**Only public documentation belongs in search.** A draft kept out of search results is not private storage. Never upload confidential material, even for testing.

## Safeguards

- **Uploading is not publishing.** Each trusted Read the Docs project gets its own secret. Preview builds do not receive it. A trusted build can use it to upload one release, but cannot make it searchable or delete it. A separate check confirms that the matching pages are live. [How publishing works](publication.md)
- **An approved website is not a verified reader.** Browser searches are allowed only from approved domains and their subdomains. Other software can imitate a browser, so this check cannot prove who is searching. [Search access rules](consumption.md)
- **Protect readers and keep search available.** Check upload sizes and links, reject links outside the version’s site, and show result text as text rather than running code from a page. Limit the number, size and duration of searches so one caller cannot tie up the service.
- **Limit access and keep secrets out of logs.** Encrypt connections, stored data and backups. Give each service only the access it needs. Record administrative changes separately; do not normally log credentials, full searches or page text. [Credential management](../DEPLOYMENT.md#provision-and-rotate-rtd-upload-credentials)
- **Check before restoring or deleting.** An old build notification must not bring back removed results. If the service cannot tell which release is live, it reports an error rather than guessing. Before deleting data, verify the exact version and its recovery protections. [Removal and recovery rules](publication.md#operator-only-version-cleanup)

## Before launch

| Team | What to decide and test |
|---|---|
| Security and site teams | Decide whether approved websites are enough or callers must prove their identity. Agree who can confirm a release is live. Test that one project cannot publish for another and that an old request cannot undo a removal. |
| Platform team | Agree how quickly service must recover and how long to keep backups. [Practise recovery](../DEPLOYMENT.md#recovery-drill) without making a removed version searchable again. |
| Publishing teams | Agree on upload limits, retries and how to handle empty versions. Test that an interrupted upload resumes without duplicates and that pages from the wrong build are rejected. |
| Search team | Choose supported languages and how to rank results. Test speed and reliability while people search across projects and new content is being uploaded. |
| Operations team | Agree who responds to alerts, which versions are supported and how long to keep logs. Test updating each service independently and replacing credentials without interrupting the others. |
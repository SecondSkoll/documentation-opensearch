# OpenSearch: operate the private search store

**Owner:** data platform. Maintain a private TLS endpoint, persistent storage, supported cluster versions, shard placement, mappings, analyzers and tested snapshots. Separate cluster administration, publication writes, consumption searches, and deletion grants. Project names and user input never become unchecked index expressions. Store one platform-named, immutable index per release; never update an active index in place.

Provision a versioned mapping for exact project/version/chunk identifiers, canonical URLs, and searchable titles and text. Disable uncontrolled field creation. Size for active, staging and rollback copies plus replicas and recovery headroom. Monitor disk watermarks, unassigned shards, heap pressure, indexing rejections, query latency and snapshot age. Apply ingestion backpressure before staging competes with reader availability.

```mermaid
sequenceDiagram
    participant A as Platform operator
    participant O as OpenSearch
    participant P as Publication and maintenance worker
    participant D as PostgreSQL
    A->>O: Snapshot and install compatible mapping template
    P->>O: Build and verify a replacement index
    P->>D: Activate after normal release checks
    P->>D: After seven days lock and claim operator-queued disabled version
    P->>O: Verify ownership and delete exact claimed index
    P->>D: Record purge outcome
```

Only the publisher's manual `remove` action queues version cleanup. The maintenance worker uses a deletion-only identity. Under the same version lock as `restore` and activation, claim a still-disabled version only if its queue entry is current and its seven-day deadline has passed. For each index verify version ownership, cluster index UUID, absence of active references and rollback protection before deleting. Skip cancelled entries; prevent activation or restore of a purging index. On ambiguous ownership retain and alert; on timeout reconcile by exact identity before retry. Never delete by wildcard or age alone. Cluster upgrades and disaster recovery belong to the platform; see the [deployment guide](../DEPLOYMENT.md).
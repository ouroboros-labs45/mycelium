# Meko Research Notes (P3 Hivemind Adapter)

Last researched: 2026-12-22 via public web docs (`docs.mekodata.ai`, `mekodata.ai`, `github.com/yugabyte/meko`, YugabyteDB ContextCon materials).
Purpose: document what Mycelium needs to wire a real `MekoClient` behind `backend/mycelium/store/meko.py` (`MekoHivemind`), and isolate open questions before P3 integration.

---

## 1. Product Overview

- **What Meko is:** YugabyteDB's agent-native context and memory engine, required as the context layer for the **ContextCon: Remember Everything** hackathon (YugabyteDB / HackerEarth).
- **Core primitives:** Organizes context into workspaces called **Datapacks**, each containing four stores:
  1. Extracted durable **memories** (facts/preferences)
  2. **Conversation** transcripts (which trigger async server-side fact extraction)
  3. **Knowledge base** (chunked & embedded uploaded documents: PDF, Markdown, TXT, JSON, CSV)
  4. **Artifacts** (content-addressed whole files/code outputs)
- **Deployment modes:**
  - **Meko Cloud:** Hosted multi-tenant service (`cloud.mekodata.ai`, MCP endpoint `https://mcp.mekodata.ai/mcp`) backed by distributed PostgreSQL (YugabyteDB + `pgvector`).
  - **Meko Local (Apache 2.0, `github.com/yugabyte/meko`):** Single Go binary (`meko start`) running locally at `http://127.0.0.1:7777` with embedded SQLite + `FTS5` + `sqlite-vec` (hybrid keyword/vector + cross-encoder reranker).
  - **BYOC (Bring Your Own Cloud):** Customer-hosted AWS EKS cluster + YugabyteDB (default RF=3) + Amazon S3 (KB docs & traces) + Amazon Bedrock Titan Text Embeddings V1 + Internal ALB.

---

## 2. Authentication

- **Meko Cloud:** Supports **OAuth** (interactive sign-in via MCP clients) and **API Keys** generated under `cloud.mekodata.ai` (`Settings -> API Keys`), sent as Bearer credentials.
- **Meko Local:** Generates a local client Bearer token retrievable via `meko token` or the local `client.token` file; passed in HTTP `Authorization: Bearer <token>`.
- **Authorization model:** Per-tool `scope` parameters (`read`/`write`/`admin`) have been deprecated/retired in favor of authenticated user identity + **datapack role grants**.
- **Unknowns:**
  - Exact Bearer/header format and base URL for Meko Cloud REST API (if publicly exposed outside MCP).
  - Whether Meko Cloud supports per-datapack scoped service-account API keys (useful so an India cell literally cannot hold credentials to the UAE datapack).

---

## 3. Namespaces & Tenancy

- **Primary isolation unit:** **Datapack** (created/managed via `datapack_create`, `datapack_list`, `datapack_describe`, `datapack_update`, `datapack_delete`, or `GET/POST /api/v1/datapacks`).
- **Agent namespaces (`agent_id`):** Inside a datapack, memories carry an `agent_id` primarily for trace attribution. Docs explicitly note that `memory_search`, `memory_get_all`, and `conversation_list` can span across a user's `agent_id` namespaces inside the same datapack.
- **Implication for Mycelium:** `agent_id` is **not** a hard residency boundary. Each `Residency` (`IN`, `UAE`, `SA`, `GLOBAL`) must map to a **separate Meko Datapack** (represented by `namespace` in `MekoClient`, e.g., `mycelium:in`, `mycelium:uae`, `mycelium:sa`, `mycelium:global`, or `{company_id}:{residency}` for multi-tenant deployments).
- **Promotion model:** Meko has `memory_promote` to move private memories into shared collective memory within a datapack (irreversible, removes the private copy). Mycelium should **not** rely on `memory_promote` for cross-residency sharing; instead `MekoHivemind` writes allowlisted `GLOBAL` aggregates explicitly into the `GLOBAL` datapack after `validate_global_aggregate()`.

---

## 4. Residency & Regions

- **Meko Cloud:** Multi-tenant hosted cloud. Public docs caution users with strict compliance/PII residency mandates to evaluate whether multi-tenant cloud fits their policy.
  - **UNKNOWN:** Which AWS/GCP regions Meko Cloud currently hosts in, and whether a tenant can pin individual datapacks to specific regions (e.g., `ap-south-1` Mumbai for `IN`, `me-central-1` UAE for `UAE`, `me-central-2` Dammam for `SA`).
- **Strict residency options:**
  - **BYOC:** Deploy separate EKS + YugabyteDB data planes in IN and UAE regions (or use YugabyteDB tablespace/geo-partitioning). Note that BYOC calls Amazon Bedrock Titan Embeddings V1 — regional availability and zero-data-retention terms in `me-central-1` / `ap-south-1` need verification.
  - **Meko Local:** Keeps all data on-host in local SQLite (`sqlite-vec`), bypassing external cloud transfer entirely — viable for hackathon demos and sovereign single-site runs.

---

## 5. Schema for Structured Rows (`Modality.TABLE`)

- **Native support:** Meko does **not** expose a typed relational table/row schema API via its memory/MCP layer.
  - `memory_add` stores plain `text` facts (`text`, `datapack_id`, `agent_id`, `conversation_id`).
  - Uploaded JSON/CSV files go into the Knowledge Base (chunked + embedded for RAG) or Artifacts (whole-file blobs). Meko docs specifically advise summarizing complex tabular/CSV records rather than dropping raw rows into memory.
- **Implication for Mycelium (confirms `docs/interfaces-v0.md §14.4(b)`):**
  - `Modality.TABLE` JSON envelopes, `validate_global_aggregate()`, and structured fields (`company_id`, `partition_id`, `residency`, `modality`, `kind`, `fact_key`, `supersedes_id`, `created_at`) live in the `MekoHivemind` adapter layer.
  - **UNKNOWN:** Whether Meko's `memory_add` / `/api/v1/memory` accepts arbitrary user-defined JSON `metadata` alongside `text`, or whether structured metadata + full `item_json` must be serialized into `text` / stored as a paired Artifact or companion SQLite metadata table.

---

## 6. Vector & Keyword Search

- **Engine:** Hybrid retrieval combining vector similarity (`pgvector` on Cloud/BYOC; `sqlite-vec` on Local) with keyword/full-text search (`FTS5` on Local) plus cross-encoder reranking.
- **Native tools:**
  - `memory_search` — searches extracted memories (supports score threshold `memory_search_min_score`).
  - `knowledgebase_search` — searches chunked uploaded documents.
  - `context_search` — unified recall across memories, conversations, and knowledge base.
- **Listing / empty queries:** Mycelium cells frequently call `hivemind.query("", partition, partitions=[...], kinds=[...], k=500)` expecting newest-first deterministic listing.
  - Semantic `memory_search` does not naturally answer empty queries; the real `MekoClient.search(..., query="")` will likely need to dispatch to `memory_get_all` (or `GET /api/v1/memory`) with adapter-side filtering and `created_at DESC` sorting.
- **Unknowns:**
  - Exact metadata filter parameters supported natively on `memory_search` / `memory_get_all` (beyond `datapack_id`, `agent_id`, `conversation_id`).
  - Pagination cursor and maximum `k` / page size (some Mycelium tests query `k=5000`).
  - Whether `memory_search` returns stable external IDs (`item_id` chosen by caller) or only Meko-generated UUIDs (if Meko generates UUIDs, `MekoClient` needs an `item_id <-> meko_id` mapping).

---

## 7. Link / Graph API & Decision Traces

- **What Meko has:**
  - **Decision Traces:** Observability/audit trails (visible in Meko's Observe / WorkbenchLM UI) capturing prompts, tool invocations (`memory_*`, `knowledgebase_*`), and context consulted.
  - **Context Graphs:** Conceptual architecture connecting conversations, memories, and decisions on YugabyteDB.
- **What is NOT exposed as a user-callable API:**
  - Across Meko's 23 documented MCP tools (`artifact_get/put`, `conversation_*` x6, `datapack_*` x5, `knowledgebase_search`, `memory_*` x8, `track_token_usage`), there is **no general-purpose graph edge API** (`link(src, dst, rel)` / `neighbors(src, rel)`).
  - There is also **no native `fact_key` contradiction check or immutable supersession chain**: `memory_add` is strictly additive (no dedupe), and `memory_update` mutates in place rather than keeping superseded history intact for traces.
- **Implication for Mycelium (confirms `docs/interfaces-v0.md §14.4(b)`):**
  - `check_contradictions()`, supersession links, and `link()`/`trace()` remain in `MekoHivemind`.
  - When implementing a real `MekoClient`, `link()`/`neighbors()` can be backed either by a Meko Artifact per decision/index (if pure-Meko is required for ContextCon judging) or a thin companion SQLite edge table.

---

## 8. Rate Limits & Quotas

- **Meko Cloud:** Plan-bounded quotas track conversation turns, memory additions, search executions, and KB storage (~100 MB on Free tier, 5 GB+ on Standard tier reported in docs/blogs).
- **Meko Local / BYOC:** No artificial API rate limits; bounded by SQLite concurrency (Local) or YugabyteDB `max_connections` and EKS node sizing (BYOC).
- **Unknowns:**
  - Exact requests-per-minute (RPM), burst limits, max single-memory payload size (bytes/chars — important for large `Modality.TABLE` JSON batches), and `429 Retry-After` behavior on Meko Cloud.

---

## 9. SDK Language & Integration Transport

- **Official Python SDK:** **None** currently in `yugabyte/meko`.
- **Available interfaces:**
  1. **Model Context Protocol (MCP):** Remote Streamable HTTP / SSE at `https://mcp.mekodata.ai/mcp` (or local `http://127.0.0.1:7777/mcp`). Usable from Python via the official `mcp` package or direct JSON-RPC over `httpx`.
  2. **REST API (`/api/v1/...`):** Confirmed on Meko Local (`http://127.0.0.1:7777/api/v1`) with `{data, error}` JSON envelopes mirroring Meko Cloud wire formats (e.g., `/api/v1/datapacks`, `/api/v1/memory`, `/api/v1/conversations`). Callable from Python using `httpx` (already present in `backend/pyproject.toml` dev deps).
- **Distribution & ARM64 note:** Meko Local ships as a Go binary (`yugabyte/meko`) and an npm wrapper (`npx @yugabytedb/meko-mcp`). On this box (`linux/aarch64`), verify prebuilt `linux/arm64` binary availability (or Go source build) before attempting local install.

---

## 10. Open Questions to Resolve Before Real Meko Wiring (P3)

1. **Cloud REST vs MCP-only:** Does Meko Cloud expose `/api/v1/*` directly over HTTPS with API keys, or is `https://mcp.mekodata.ai/mcp` (MCP JSON-RPC) the only Cloud programmatic surface?
2. **Custom IDs & arbitrary metadata:** Does `memory_add` / `POST /api/v1/memory` accept caller-chosen IDs (`mem_...`) and arbitrary JSON `metadata` (with server-side filter support), or only plain `text` + Meko-generated UUIDs?
3. **Payload size ceiling:** What is the max size of a single `memory_add` / `artifact_put` payload? (`dubai_compliance` sales batches and `order_batch` TABLE items can be tens of KB of JSON.)
4. **Pagination & `k` limits:** What is the max page size for `memory_get_all` and `memory_search`? (Existing cells query up to `k=5000`.)
5. **Cloud regions & datapack pinning:** Can Meko Cloud pin datapacks to specific regions (`IN` / `UAE`), or do we need Meko Local / BYOC for real geographic residency?
6. **Per-datapack API keys:** Can API keys be scoped to a single datapack so an India worker cannot authenticate against the UAE datapack?
7. **Rate limits & retries:** What are the exact RPM / write quotas on the ContextCon hackathon tier, and does bulk seeding (`seed/company.json` + synthetic quarters) need batching or throttling?
8. **Decision trace integration:** For ContextCon's "Best Auditability" / "Best Use of Shared Memory" criteria, should `MekoHivemind.link()` also mirror decision traces into Meko's native conversation/artifact/trace views so they show up in Meko's Observe dashboard?
9. **ARM64 binary:** Does `github.com/yugabyte/meko` publish `linux/arm64` releases for running Meko Local on `bramble`?

---

## 11. Findings from running Meko Local (2026-12-22, linux/arm64)

Tested against `meko 1.20261215.0` (release asset `meko-1.20261215.0-linux-arm64.tar.gz`, sha256 checked against the
release's `SHA256SUMS`) with the REST API at `/api/v1`, plus a read of the Apache-2.0 source (`yugabyte/meko`).
Implemented as `backend/mycelium/store/meko_local.py` (`MekoLocalClient`); see the module docstring.

**Answers to section 10**

1. **Cloud REST vs MCP-only.** *Not resolved for Cloud.* Meko Local's REST has `POST /datapacks/{id}/memories` and
   `POST /datapacks/{id}/search`, and its source says Cloud's own REST has no route that adds a memory or searches
   (Cloud is reached through MCP tools). `MekoLocalClient` therefore targets Meko Local; a Cloud client would speak MCP.
2. **Custom ids and metadata.** *Metadata yes, custom ids no.* `memory_add` takes any JSON object as `metadata`, returns
   it on every search hit (Meko adds `meko_*` keys), and `filters` match it (equality, any-of list, AND across keys,
   plus `ne/gt/lt/in/contains`...). Ids are Meko-generated UUIDs, so the client stores our `item_id` in metadata and keeps
   an `item_id <-> meko_id` map in its sidecar.
3. **Payload ceiling.** A 124 KB `item_json` round-tripped unchanged (Local). Cloud's limit is still unknown.
4. **Pagination / `k`.** `search` accepted `limit=1000`. `GET /memories` pages at 100 max; the MCP `memory_get_all` returns
   only the newest 20. Neither takes metadata filters, which is why empty-query listing runs from the sidecar.
5. **Cloud regions / datapack pinning.** Not answerable from Local. Local keeps data on-host.
6. **Per-datapack keys.** Not answerable from Local (single local token).
7. **Rate limits.** None on Local: 10 adds took 0.1 s, a search about 20 ms.
8. **Decision traces.** Not mirrored yet. Evidence edges live in the sidecar, not in Meko's trace views.
9. **ARM64 binary.** **Yes**: `meko-<ver>-linux-arm64.tar.gz` is published (also linux-x64, darwin-arm64).

**Behaviours that shaped the client**

- Semantic search drops weak matches, so an empty or generic query (`""`, `"*"`) returns **nothing**.
  Listing therefore comes from the sidecar (newest first, with filters).
- Hits carry a `score`. Relevant hits scored 0.23-0.42 and unrelated ones 0.10-0.16 on our tiny corpus, so the client
  applies `min_score=0.2`. Tune this on real data.
- Embeddings are weak on exact ids (`ORD-99`) so keyword queries are hybrid: semantic hits first, exact-term matches fill.
- `memory_add` does not dedupe: replacing an item adds the new copy, then deletes the old one
  (`DELETE /memories/{id}?datapack_id=`), so a failed write never loses the previous version.
- `meko start` binds `127.0.0.1` only, default port 7777 (clashes with logperch on that box; use `--port`).
- Call-home usage stats (counts/versions only) are on by default; set `MEKO_CALL_HOME=false` to turn them off.
- Data dir paths over ~100 bytes fail (unix sockets); use a short `--data-dir`.

**Verified**

- `tests/test_meko.py` runs the same parity suite on SQLite, the in-memory fake, `MekoLocalClient` + a stub of the API,
  and (with `MEKO_URL`/`MEKO_TOKEN` set) a real Meko Local: all pass.
- The full biryani demo story (all 11 steps) ran with `MYCELIUM_HIVEMIND=meko` against real Meko Local: 358 memories landed
  across three datapacks (`...:in` 303, `...:uae` 42, `...:global` 13); UAE data exists only in the UAE datapack.

**How to run it**

```bash
# install (check the sha256 against the release's SHA256SUMS)
gh release download meko-v1.20261215.0 -R yugabyte/meko -p 'meko-*-linux-arm64.tar.gz' -p SHA256SUMS
MEKO_CALL_HOME=false meko start --port 7790 --data-dir /tmp/mk
export MEKO_URL=http://127.0.0.1:7790 MEKO_TOKEN=$(meko token)
cd backend && python -m pytest tests/test_meko.py            # includes the live backend
MYCELIUM_HIVEMIND=meko python -m mycelium.api.run            # whole app on Meko
```

**Still open:** Cloud transport (MCP) and its filter-less search; Cloud region pinning and per-datapack keys; whether
to mirror evidence edges into Meko artifacts/traces for the "Best Auditability" criterion; `min_score` tuning on real data.

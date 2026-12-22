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

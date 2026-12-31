English | [中文](README.zh.md)

# tdai-wiki-pipeline

A lightweight, Python-stdlib-only CLI and private memory-to-wiki pipeline for **[TDAI (TencentDB-Agent-Memory)](https://github.com/TencentCloud/TencentDB-Agent-Memory) Knowledge (`llm_wiki`)**: **zero third-party dependencies for managing any `llm_wiki` and safely persisting a native agent's personal L1 memories into its isolated private wiki**.

> **How this pairs with [tdai-wiki-domain-kit](https://github.com/xiaoxi-kobo/tdai-wiki-domain-kit)**:
> - **`tdai-wiki-pipeline` (this repo)**: lightweight single-agent / ops foundation — KS & Meta CLI (`kb.py`), private personal L1 → private wiki sync (`conv2wiki.py --personal-only`), and JEV endpoint probe (`verify_jev.py`).
> - **`tdai-wiki-domain-kit`**: full multi-AI shared knowledge base kit — frozen coarse-grained shared domains (`bind: []`), stateless Streamable HTTP MCP gateway, semantic sidecar deduplication, transactional compilation, safe domain merging, and weekly governance.

> **Sanitized capability repository**: code, sanitized example templates, and unit tests only — zero real credentials, public IPs, private domains, live tenant/user/agent/wiki IDs, or real wiki content.

---

## Why This Exists

TDAI's MemoryKnowledge service (hereafter KS, default `:8424/v3`) is a **document-compiled wiki**:

1. **It does not grow pages out of conversations by itself.** KS only accepts `raw/` source files and compiles them via LLM (`ingest`), with write endpoints protected by `Authorization: Bearer <KNOWLEDGE_SERVICE_KEY>`. Putting this into cron or agent scripts needs a stdlib CLI.
2. **API-created wikis are invisible to agents unless registered properly.** Creating a wiki via API skips three steps that the web panel performs: registering the meta asset, writing the core detail record (which requires a non-null `owner_user_id`), and updating `agent-fixed-asset` bindings. Because `agent-fixed-asset/list` defaults to 20 items and `set` replaces the entire binding table, naive scripts easily truncate existing bindings.
3. **Private memory needs a physically isolated loop.** A native agent's personal L1 memories (plans, preferences, private life, debugging context) should sync strictly into that agent's **private wiki**, never blindly dumped into a multi-AI shared pool by a background script.

---

## What It Does

```
Personal chats → TDAI Core L1 memories → conv2wiki.py (--personal-only) → Private Wiki raw/ → ingest compile
                                                                                                    ↓
                                                                     kb.py register --bind <agent_id> (agent-private)
```

| File | Role | Highlights |
|---|---|---|
| `kb.py` | TDAI Knowledge + Meta CLI | Stdlib-only; `list / create / register / status / push / ingest / pages / read / search`; idempotent `register` with **fully paginated `agent-fixed-asset` merge** (prevents 20-item truncation) and null-safe `page_count` formatting |
| `conv2wiki.py` | Incremental L1 → Private Wiki sync | Stdlib-only; LLM scope classifier (`personal/team/both/howto/skip`, routing how-to procedures to skills), **reverse-pagination cursor fix** so newer L1 items are never missed, and **`--personal-only --personal-wiki`** for strict private-wiki isolation (still supports optional `--team-wiki` in simple single-host setups) |
| `verify_jev.py` | JEV (System One) probe | Reads key from `.env` without ever printing it; tests `noul / choice / score` in one run |
| `seeds/agent-self-intro.example.md` | Sanitized agent intro template | Copy, customize locally, and seed a private wiki via `kb.py push` |

---

## How to Use It

### 1. Prerequisites & Environment Variables

- **Python 3.9+** (zero third-party dependencies).
- A running **TDAI deployment** (Knowledge `:8424/v3`, Core `:8420`).

```bash
export KS_URL=http://127.0.0.1:8424/v3
export CORE_URL=http://127.0.0.1:8420
export KNOWLEDGE_SERVICE_KEY=<your-knowledge-service-key>
export TDAI_ADMIN_KEY=<your-admin-key>          # required for kb.py register
export TDAI_USER_KEY=<your-user-key>            # required for kb.py register
export TEAM_ID=team-xxxxxxxx
export TDAI_USER_ID=usr-xxxxxxxx
export MY_AGENT_ID=agt-xxxxxxxx
export TDAI_PRIVATE_PERSONAL_WIKI_ID=wiki-xxxx  # private wiki ID (keep outside shared domain_map)
```

### 2. Create, Register, Push, and Compile with `kb.py`

```bash
# 1) List all wikis in the team
./kb.py list

# 2) Create a private wiki (pass --user or set $TDAI_USER_ID so owner_user_id is populated)
./kb.py --team "$TEAM_ID" create "Personal Knowledge & Plans"
# → wiki-xxxx1111

# 3) Idempotently register meta asset + core detail and safely merge-bind to your agent
./kb.py --team "$TEAM_ID" register wiki-xxxx1111 \
  --summary "One-line summary (≤250 chars shown in TDAI injection cards)" \
  --bind "$MY_AGENT_ID"

# 4) Upload raw files (≤10 files / ≤20MB per call) and compile
./kb.py --team "$TEAM_ID" push wiki-xxxx1111 docs/*.md
./kb.py --team "$TEAM_ID" ingest wiki-xxxx1111 --wait

# 5) Inspect & search
./kb.py pages wiki-xxxx1111
./kb.py read  wiki-xxxx1111 --page overview.md
./kb.py search wiki-xxxx1111 "search query"
```

### 3. Sync Personal L1 into Your Isolated Private Wiki (`conv2wiki.py`)

In a multi-AI setup, use `--personal-only` so this script persists **personal L1 → private wiki only**, while shared domains are written via `tdai-wiki-domain-kit`'s MCP gateway (active writes + nightly review fallback):

```bash
# 1) Dry run: fetch new L1 memories since cursor and preview sorting (writes nothing)
./conv2wiki.py --personal-only --personal-wiki "$TDAI_PRIVATE_PERSONAL_WIKI_ID" --dry-run

# 2) Apply: push private raw markdown, trigger ingest, and advance local cursor
./conv2wiki.py --apply --personal-only --personal-wiki "$TDAI_PRIVATE_PERSONAL_WIKI_ID"
```

Example nightly cron:

```cron
40 23 * * *  python3 /path/to/tdai-wiki-pipeline/conv2wiki.py --apply --personal-only --personal-wiki "$TDAI_PRIVATE_PERSONAL_WIKI_ID"
```

> For a lightweight single-host two-wiki setup, you can omit `--personal-only` and pass both `--personal-wiki` and `--team-wiki` (with optional `--no-llm` rule-based fallback).

### 4. Run Unit Tests (Including Secret-Leak Audit)

```bash
python3 -m unittest discover -s tests -v
```

### 5. Probe JEV Endpoint (Optional)

```bash
./verify_jev.py --endpoint https://your-jev-endpoint/v1/systemone --model @makers/jev
```

---

## Isolation Model & Common Pitfalls

- **Isolation relies on binding and registry separation, not `visibility`**: KS has one global write key (`KNOWLEDGE_SERVICE_KEY`), and `knowledge_wiki.visibility` is not enforced as an ACL filter.
  - **Private wikis**: bind via `kb.py register --bind <agent_id>` and **exclude from the shared MCP `domain_map.json`**.
  - **Shared domains**: keep `bind: []` (bound to no single agent) and access exclusively via `tdai-wiki` MCP.
- **Ingest model configuration**: KS `ingest` reads the container's `LLM_MODEL` environment variable (recommended to separate from `MEMORY_LLM_MODEL` and recreate the container after edits).
- **Quick troubleshooting**:

| Symptom | Cause & Fix |
|---|---|
| `401 unauthorized: valid service key required` | Use `Authorization: Bearer <KNOWLEDGE_SERVICE_KEY>` |
| `400 user_id: expected string, received null` | Pass `--user` / `$TDAI_USER_ID` when calling `kb.py create` |
| `409 busy` | Another ingest job is running; pass `--on-busy replace` or wait |
| Existing bindings lost after binding a new wiki | `/v3/meta/agent-fixed-asset/list` defaults to 20 rows and `set` replaces the whole table — always use `kb.py register` |
| Newer L1 entries skipped under high volume | `/v2/atomic/query` returns newest-first; updated `conv2wiki.py` paginates back to `since` before slicing the earliest `limit` entries |

## License

[MITNC-1.0](LICENSE) (MIT + NO CLAUDE).

中文 | [English](README.md)

# tdai-wiki-pipeline

面向 **[TDAI（TencentDB-Agent-Memory）](https://github.com/TencentCloud/TencentDB-Agent-Memory) Knowledge（`llm_wiki`）** 的轻量纯标准库 CLI 与私有记忆沉淀流水线：**零第三方依赖、开箱管理任意 `llm_wiki`，并把原生 Agent 的个人 L1 原子记忆安全沉淀到专属私有库**。

> **与 [tdai-wiki-domain-kit](https://github.com/xiaoxi-kobo/tdai-wiki-domain-kit) 的分工**：
> - **`tdai-wiki-pipeline`（本仓库）**：轻量单机/个人底座 —— 负责底层 KS & Meta CLI（`kb.py`）、个人私有 L1 → 专属私有 Wiki 沉淀（`conv2wiki.py --personal-only`）与 JEV 探针（`verify_jev.py`）。
> - **`tdai-wiki-domain-kit`**：多 AI 共享知识库工程套件 —— 负责冻结粗粒度共享大域（`bind: []`）、无状态 Streamable HTTP MCP 统一读写网关、语义侧车去重、事务编译、安全合域与周度治理。

> **脱敏与能力仓库原则**：本仓库只保留代码、脱敏模板与单元测试，不含任何真实密钥、公网 IP、私有域名、真实租户/用户/Agent/Wiki ID 或实例 wiki 内容。

---

## 为什么要做这个项目

TDAI 的 MemoryKnowledge（下称 KS，默认 `:8424/v3`）本质上是一个**文档编译型知识库**：

1. **不会自己从对话长出页面**：它只接收 `raw/` 源文件并由 LLM 编译（`ingest`），写接口需要 `Authorization: Bearer <KNOWLEDGE_SERVICE_KEY>`；人工在面板点点点难以放进 cron 或 Agent 工具链，需要一个纯标准库 CLI。
2. **纯 API 建的库默认注入不进 Agent**：必须补齐「Meta Asset 登记 + 内核明细写入（需带 `owner_user_id`）+ `agent-fixed-asset` 全量翻页合并绑定」三步；而且 `agent-fixed-asset/list` 默认只返回 20 条、`set` 是整表替换语义，手写极易截断丢绑定。
3. **私有记忆需要物理隔离闭环**：原生 Agent 的个人 L1 记忆（个人计划、生活习惯、操作细节）应该只沉淀进该 Agent 的**专属私有 Wiki**，绝不能由后台脚本盲目灌入多 AI 共享知识库。

---

## 有什么用（核心能力）

```
个人对话 → TDAI Core L1 原子记忆 → conv2wiki.py (--personal-only) → 专属私有 Wiki raw/ → ingest 编译
                                                                                              ↓
                                                                   kb.py register --bind <agent_id>（仅绑给本 Agent）
```

| 文件 | 作用 | 亮点 |
|---|---|---|
| `kb.py` | TDAI Knowledge + Meta 命令行工具 | 纯标准库；覆盖 `list / create / register / status / push / ingest / pages / read / search`；`register` 幂等补齐 Meta/内核明细，并**全量翻页合并 `agent-fixed-asset` 绑定防 20 条截断** |
| `conv2wiki.py` | L1 原子记忆 → 专属私有 Wiki 增量沉淀 | 纯标准库；支持 LLM 分拣（`personal/team/both/howto/skip`，过滤「怎么做」留给 skill）、**倒序翻页单调游标**不漏新记忆、**`--personal-only --personal-wiki`** 与共享域彻底物理隔离（亦保留 `--team-wiki` 单机双库兼容模式） |
| `verify_jev.py` | JEV（System One）决策端点自检脚本 | 只从 `.env` 读 key、永不打印全文；一次验证 `noul / choice / score` 三种题型 |
| `seeds/agent-self-intro.example.md` | Agent 自我介绍页脱敏种子模板 | 复制填写后用 `kb.py push` 快速初始化私有库 |

---

## 怎么用

### 1. 前置条件与环境变量

- **Python 3.9+**（零第三方依赖）。
- 运行中的 **TDAI 部署**（Knowledge `:8424/v3`、Core `:8420`）。

```bash
export KS_URL=http://127.0.0.1:8424/v3
export CORE_URL=http://127.0.0.1:8420
export KNOWLEDGE_SERVICE_KEY=<your-knowledge-service-key>
export TDAI_ADMIN_KEY=<your-admin-key>          # kb.py register 需要
export TDAI_USER_KEY=<your-user-key>            # kb.py register 需要
export TEAM_ID=team-xxxxxxxx
export TDAI_USER_ID=usr-xxxxxxxx
export MY_AGENT_ID=agt-xxxxxxxx
export TDAI_PRIVATE_PERSONAL_WIKI_ID=wiki-xxxx  # 专属私有库 ID（不要放进共享 domain_map）
```

### 2. 用 `kb.py` 建库、登记绑定并推源编译

```bash
# 1) 查看当前团队全部 wiki
./kb.py list

# 2) 创建专属私有 wiki（注意传 --user 或设 $TDAI_USER_ID，避免后续内核明细校验失败）
./kb.py --team "$TEAM_ID" create "个人知识与计划"
# → wiki-xxxx1111

# 3) 幂等登记 Meta Asset + 内核明细，并安全合并绑定给指定 Agent（不会覆盖已有绑定）
./kb.py --team "$TEAM_ID" register wiki-xxxx1111 \
  --summary "一句话摘要（≤250 字，供 TDAI 注入卡片展示）" \
  --bind "$MY_AGENT_ID"

# 4) 推源文件并等待编译完成（单次 ≤10 文件 / ≤20MB）
./kb.py --team "$TEAM_ID" push wiki-xxxx1111 docs/*.md
./kb.py --team "$TEAM_ID" ingest wiki-xxxx1111 --wait

# 5) 查看与检索
./kb.py pages wiki-xxxx1111
./kb.py read  wiki-xxxx1111 --page overview.md
./kb.py search wiki-xxxx1111 "检索关键词"
```

### 3. 用 `conv2wiki.py` 把个人 L1 沉淀到专属私有库（推荐模式）

在多 AI 共享体系下，强烈推荐使用 `--personal-only` 模式——本脚本只负责**私人 L1 → 专属私有 Wiki**，共享知识库交由各 AI 通过 `tdai-wiki-domain-kit` 的 MCP 主动写入 + 夜间每日复盘兜底：

```bash
# 1) 预演：拉取游标之后的新 L1 并打印分拣结果（不写任何数据）
./conv2wiki.py --personal-only --personal-wiki "$TDAI_PRIVATE_PERSONAL_WIKI_ID" --dry-run

# 2) 实际执行：仅推送 raw 并触发私有库 ingest，推进本地游标
./conv2wiki.py --apply --personal-only --personal-wiki "$TDAI_PRIVATE_PERSONAL_WIKI_ID"
```

定时任务示例（每晚 23:40 静默同步私有库）：

```cron
40 23 * * *  python3 /path/to/tdai-wiki-pipeline/conv2wiki.py --apply --personal-only --personal-wiki "$TDAI_PRIVATE_PERSONAL_WIKI_ID"
```

> 若在纯单机简单场景下确实只需要「1 个个人库 + 1 个团队库」，仍可省略 `--personal-only` 并同时传入 `--personal-wiki` 与 `--team-wiki`（支持 `--no-llm` 规则改写兜底）。

### 4. 运行测试（含脱敏自检）

```bash
python3 -m unittest discover -s tests -v
```

### 5. JEV 端点自检（可选）

```bash
./verify_jev.py --endpoint https://your-jev-endpoint/v1/systemone --model @makers/jev
```

---

## 权限隔离模型与常见坑

- **权限隔离靠绑定，不靠 `visibility` 字段**：KS 写接口只有全局 `KNOWLEDGE_SERVICE_KEY`，`knowledge_wiki.visibility` 目前不参与访问过滤。隔离「私有库 / 共享库」的正确方式是：
  - **私有库**：`kb.py register --bind <agent_id>` 仅绑给所属 Agent，且**不登记到 MCP 共享 `domain_map.json`**；
  - **共享库**：`bind: []`（不绑给任何单个 Agent），统一通过 `tdai-wiki` MCP 按需读写。
- **编译模型配置**：KS `ingest` 使用容器环境变量 `LLM_MODEL`（建议与 `MEMORY_LLM_MODEL` 分离，修改后重建容器生效）。
- **高频报错速查**：

| 症状 | 原因与处理 |
|---|---|
| `401 unauthorized: valid service key required` | 请求头需为 `Authorization: Bearer <KNOWLEDGE_SERVICE_KEY>` |
| `400 user_id: expected string, received null` | `create` 时未传 `user_id`，导致后续 `/v3/knowledge/create` 失败 |
| `409 busy` | 同库已有在途编译任务；加 `--on-busy replace` 或等待完成 |
| 绑完新库后旧绑定消失 | `/v3/meta/agent-fixed-asset/list` 默认只回 20 条且 `set` 为整表替换；务必使用本仓库 `kb.py register` |
| L1 增量漏掉新条目 | `/v2/atomic/query` 按时间倒序返回；新版 `conv2wiki.py` 已改为逐页倒序翻至游标截断再正序取前 N 条 |

## License

[MITNC-1.0](LICENSE)（MIT + NO CLAUDE）。

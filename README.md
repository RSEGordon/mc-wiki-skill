# MC Wiki Skill

本地离线的 Minecraft Java 版知识查询。它把 `mc_wiki` 工具、查证流程 Skill 和索引脚本放在一起，适合查询数值、生成条件、掉落、版本变迁、红石微时序、建筑和 TechMC 技术资料。

> **运行前请注意**　仓库只包含代码和文档，不包含本地 Wiki、反编译源码和 ChromaDB 数据。默认数据目录是 `~/桌面/MinecraftFile/`，查询前需要先准备这套本地数据。工具不联网回答。

## 你能问什么

- `wiki_search` 查本地 Wiki 页面
- `wiki_read` 读取页面原文，可用 `focus` 只返回相关段落
- `source` 查询反编译的 Minecraft 源码
- `announce` 查询版本更新公告
- `techmc` 查询红石、方块更新、微时序和储电体系
- `library` 查询建筑库和红石库
- `skill` 读取完整查证流程
- `help` 查看模式和推荐顺序

## 最小调用示例

插件注册后，直接调用只读工具。先查页面，再读取页面正文。技术问题和建筑问题可以使用对应模式。

```json
{"mode":"wiki_search","query":"活塞"}
```

```json
{"mode":"wiki_read","page":"Piston","focus":"时序"}
```

```json
{"mode":"techmc","query":"零刻脉冲的更新顺序"}
```

`mc_wiki` 返回文本结果，不会修改本地数据。中文问题优先使用中文查询，找不到时再根据 `wiki_search` 返回的页面名读取英文页面。

## 装到 Hermes

```bash
cp -r skill        ~/.hermes/skills/minecraft-wiki
cp -r plugin       ~/.hermes/plugins/mc-wiki
cp lib/tool_result_text.py ~/.hermes/lib/tool_result_text.py
cp scripts/*.py    ~/.hermes/bin/
```

- 路径按 `~/.hermes` 的目录布局写成。插件会从 `parents[2]/lib` 找共用库，从 `~/.hermes/bin` 找查询器。
- 装完重启 gateway 才会加载新插件。
- 源码目录扫描是自动的。工具会选择版本号最新、且 `net/minecraft` 下 Java 文件数量足够的目录。
- 其他 Agent 运行时需要把上面路径换成对应的 Skill、插件和脚本目录，并让查询器能访问默认数据目录。

## 仓库结构

| 目录 | 文件 | 干什么 |
| --- | --- | --- |
| `skill/` | `SKILL.md` | 查证流程本体：几层数据源、每种题走哪节、实战踩过的反模式 |
| `skill/references/` | 36 篇 `.md` | 按专题落下来的模板：跨版本 L1 fact、亡灵日烧、僵尸猪灵增援、建筑、附魔、箭猪炮等 |
| `plugin/` | `__init__.py`、`plugin.yaml` | Hermes 插件 `mc-wiki`，注册 `mc_wiki` 工具，只读本地资料 |
| `lib/` | `tool_result_text.py` | 插件共用的返回值包装 |
| `scripts/` | `mc_wiki_lookup.py` | 查询后端，插件调用的就是它 |
| | `mcdelta_search.py`、`build_mcdelta_index.py` | mcdelta 版本差异库的查询脚本和索引构建 |
| | `mc_announce_index.py`、`mc_changelog_index.py` | 版本公告和 changelog 页的索引刷新 |
| `scripts/build/` | 11 个脚本 | 建库和更新端脚本，见维护章节 |

## mc_wiki 的八个模式

| mode | 查什么 |
| --- | --- |
| `announce` | 版本更新公告产物。没有 query 时列出全部版本 |
| `wiki_search` | 在本地 Wiki 副本里按关键词找页面 |
| `wiki_read` | 读某一页原文，可用 `focus` 只回相关段落 |
| `source` | 在反编译源码里搜类名或方法名 |
| `techmc` | TechMC 技术文档，包括红石、方块更新、微时序和储电体系 |
| `library` | 自己整理的建筑库和红石库 |
| `skill` | 直接返回 `skill/SKILL.md` 的查证流程 |
| `help` | 列出全部模式和推荐顺序 |

## 维护者章节

下面的内容用于更新索引和重建数据。普通使用者可以跳过。

### 建库和更新（`scripts/build/`）

| 脚本 | 干什么 |
| --- | --- |
| `wiki_sync.py` | 从 Minecraft Wiki 拉页面。首次全量，之后按 recentchanges 增量，走 checkpoint |
| `wiki_weekly_update.py` | 每周增量：下新页、写进 `Wiki/pages/`、把新页追加进 `minecraft_wiki_v3` |
| `_chroma_ingest_inner.py` | ChromaDB 入库内核，靠内容哈希去重，重复运行不会产生双份 |
| `wiki_backfill_manual.py`、`wiki_backfill_now.py` | 补入库，支持指定页面或立即补入，断点同样靠 dedupe |
| `build_knowledge_base_v3.py` | 从零建立 `minecraft_wiki_v3`，包含 Wiki 页面、源码和译名 |
| `rebuild_minecraft_kb.py` | 重建带中英文语言链的 Wiki 知识库，先在临时目录验证再覆盖 |
| `wiki_translation_builder.py` | 生成早期中英译名映射 |
| `build_mc_glossary.py` | 从 Mojang 官方 `zh_cn.json` 生成 `mc_glossary_official.json` |
| `ingest_techmc.py` | TechMC 建库，解析 frontmatter、归一化页面并入库 |
| `redstone_index.py` | 红石文章库索引 |

建库统一用 cron 目录的 venv（`~/.hermes/cron/.venv-3.12`，带 chromadb 1.5、sentence-transformers 和 numpy 2.4）。系统 Python 和 `execute_code` sandbox 无法替代这套环境。建筑库和红石 external 的两批抓取脚本当时写在 `/tmp`，没有纳入仓库。

### 当前本地数据快照

仓库只有代码和文档。下面的路径和规模来自维护机的本地快照，更新数据后需要重新核对。

| 数据 | 路径 | 规模 |
| --- | --- | --- |
| ChromaDB 知识库 | `Base/chroma_db`，collection `minecraft_wiki_v3` | 约 18.7 万条 |
| 本地 Wiki 副本 | `Wiki/pages/` | 5.6 万页 |
| 反编译源码 | `src_*` | 9 个版本 |
| TechMC KB | `TechMC/kb/chroma_db`，collection `techmc_v1` | 1186 chunks |
| TechMC 原文 | `TechMC/articles/` | 分类 md |
| 建筑库 | `Building/articles/` | 11 类 |
| 红石库 | `Redstone/articles/`、`Redstone/external/` | 18 类 + 44 页原始 wikitext |
| mcdelta 版本差异 | `MC/mcdelta/` | 9739 条差异 / 449 个版本 |
| 版本更新公告 | `MC/版本更新公告/` | 每版 md / pdf / png |
| 译名表 | `mc_glossary_official.json` | 译名和 Wiki 页索引 |

ChromaDB 查询必须使用带 chromadb 和 numpy 兼容版本的 venv Python。系统 Python 或 `execute_code` sandbox 跑不动。

## 来源

Skill 框架来自 [en1r0py1865/minecraft-skill](https://github.com/en1r0py1865/minecraft-skill)，之后按本地数据源、群聊场景和多次实战重写了大部分内容，`references/` 里都是实际使用过的模板。

TechMC 文档部分引用 [techmc-wiki/Articles](https://github.com/techmc-wiki/Articles)（CC BY-NC-SA 4.0）。Minecraft 及其内容归 Mojang 所有。

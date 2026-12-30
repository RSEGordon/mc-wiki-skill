# MC Wiki Skill

本地离线的 Minecraft Java 版知识查询：一个 `mc_wiki` 工具 + 一份查证流程 skill + 几个索引脚本。
群里或私底下问 MC 的数值、生成条件、掉落、版本变迁、红石微时序，都走这套，不联网。

## 里面有什么

| 目录 | 文件 | 干什么 |
| --- | --- | --- |
| `skill/` | `SKILL.md` | 查证流程本体：几层数据源、每种题走哪节、实战踩过的反模式 |
| `skill/references/` | 36 篇 `.md` | 按专题落下来的模板：跨版本 L1 fact、亡灵日烧、僵尸猪灵增援、建筑、附魔、箭猪炮…… |
| `plugin/` | `__init__.py`、`plugin.yaml` | Hermes 插件 `mc-wiki`，注册 `mc_wiki` 工具（只读通道） |
| `lib/` | `tool_result_text.py` | 插件共用的返回值包装。Hermes 的 tool handler 只认字符串，返回 dict 会被静默丢掉 |
| `scripts/` | `mc_wiki_lookup.py` | 查询后端，插件调的就是它。八个模式全在这一个文件里 |
| | `mcdelta_search.py`、`build_mcdelta_index.py` | mcdelta 版本差异库的查询脚本和索引构建 |
| | `mc_announce_index.py`、`mc_changelog_index.py` | 版本公告、changelog 页的索引刷新 |
| `scripts/build/` | 11 个 | 建库 / 更新端的脚本，见下表 |

## 建库和更新（scripts/build/）

| 脚本 | 干什么 |
| --- | --- |
| `wiki_sync.py` | 从 Minecraft Wiki 拉页面。首次全量（约 5 万页），之后按 recentchanges 增量，走 checkpoint |
| `wiki_weekly_update.py` | 每周增量：下新页 → 写进 `Wiki/pages/` → 调入库把新页追加进 `minecraft_wiki_v3` |
| `_chroma_ingest_inner.py` | ChromaDB 入库内核，独立进程跑，靠内容哈希去重，重复跑不会双份 |
| `wiki_backfill_manual.py`、`wiki_backfill_now.py` | 补入库（指定页面 / 不等周更立刻补），断点同样靠 dedupe |
| `build_knowledge_base_v3.py` | 从零建 `minecraft_wiki_v3`：Wiki 页面 + 源码（每个 .java 一条 chunk）+ 译名 |
| `rebuild_minecraft_kb.py` | 重建带中英文语言链的 Wiki 知识库（先在临时目录建好，验过再覆盖） |
| `wiki_translation_builder.py` | 生成中英译名映射的早期版本（手写词典 + 英文页名推导） |
| `build_mc_glossary.py` | 现在用的译名流程：从 Mojang 官方 zh_cn.json 生成 `mc_glossary_official.json`（译名 + wiki 页索引），一份产物当权威 |
| `ingest_techmc.py` | TechMC 建库：解析 frontmatter、归一化到 `kb/pages/`、建 zh↔en 映射、入 `techmc_v1` |
| `redstone_index.py` | 红石文章库索引 |

建库统一用 cron 目录的 venv（`~/.hermes/cron/.venv-3.12`，带 chromadb 1.5 + sentence-transformers + numpy 2.4），系统 python 和 `execute_code` 的 sandbox 都跑不了。建筑库 / 红石 external 那两批抓取脚本当时写在 /tmp，没留档，没进仓库。

## mc_wiki 的八个模式

| mode | 查什么 |
| --- | --- |
| `announce` | 版本更新公告产物（中文玩家向，不带 query 时列全部版本） |
| `wiki_search` | 在本地 Wiki 副本里按关键词找页面 |
| `wiki_read` | 读某一页原文，可用 `focus` 只回相关段落 |
| `source` | 在反编译源码里搜类名 / 方法名 |
| `techmc` | TechMC 技术文档（红石、方块更新、微时序、储电体系） |
| `library` | 自己攒的建筑库 + 红石库（社区教程和 wiki 摘编） |
| `skill` | 直接返回 `skill/SKILL.md` 的查证流程 |
| `help` | 列全部 mode 和推荐顺序 |

## 数据源（不在这个仓库里）

仓库只有代码和文档。数据全在本机 `~/桌面/MinecraftFile/` 下，`mc_wiki_lookup.py` 的 `MC_ROOT` 指的就是它：

| 数据 | 路径 | 规模 |
| --- | --- | --- |
| ChromaDB 知识库 | `Base/chroma_db`，collection `minecraft_wiki_v3` | 约 18.7 万条 |
| 本地 Wiki 副本 | `Wiki/pages/` | 5.6 万页 |
| 反编译源码 | `src_*`（release 全留，预览版只留最新 3 个） | 9 个版本 |
| TechMC KB | `TechMC/kb/chroma_db`，collection `techmc_v1` | 1186 chunks |
| TechMC 原文 | `TechMC/articles/` | 分类 md |
| 建筑库 | `Building/articles/` | 11 类 |
| 红石库 | `Redstone/articles/`、`Redstone/external/` | 18 类 + 44 页原始 wikitext |
| mcdelta 版本差异 | `MC/mcdelta/` | 9739 条差异 / 449 个版本 |
| 版本更新公告 | `MC/版本更新公告/` | 每版 md / pdf / png |
| 译名表 | `mc_glossary_official.json`（Mojang 官方 zh_cn 生成） | 译名 + wiki 页索引 |

ChromaDB 的查询必须用带 chromadb + numpy 兼容的 venv python；系统 python 或 `execute_code` 的 sandbox 跑不动。

## 装到 Hermes

```bash
cp -r skill        ~/.hermes/skills/minecraft-wiki
cp -r plugin       ~/.hermes/plugins/mc-wiki
cp lib/tool_result_text.py ~/.hermes/lib/tool_result_text.py
cp scripts/*.py    ~/.hermes/bin/
```

- 路径是按 `~/.hermes` 的目录布局写的（插件从 `parents[2]/lib` 找共用库，从 `~/.hermes/bin` 找查询器）
- 装完重启 gateway 才认新插件
- 源码目录扫描是自动的：挑版本号最新、且 `net/minecraft` 下 java 文件数量像样的那一棵

## 来源

skill 框架来自 [en1r0py1865/minecraft-skill](https://github.com/en1r0py1865/minecraft-skill)，之后按这边的数据源、群聊场景和几十次实战重写了绝大部分内容，`references/` 里都是自己踩出来的模板。
TechMC 文档部分引用 [techmc-wiki/Articles](https://github.com/techmc-wiki/Articles)（CC BY-NC-SA 4.0）。Minecraft 及其内容归 Mojang 所有。

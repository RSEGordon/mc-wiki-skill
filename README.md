# MC Wiki Skill

**简体中文** · [English](README.en.md)

本地离线的 **Minecraft Java 版** 知识查询套件。将 `mc_wiki` 查询插件、查证流程 Skill 与知识库构建脚本打包在一起，用于精准查证数值、生成条件、掉落、版本变迁、红石微时序、建筑与 TechMC 技术资料。

[查证流程 Skill](skill/SKILL.md) · [插件源码](plugin/__init__.py) · [查询脚本](scripts/mc_wiki_lookup.py)

> **运行前请注意**：仓库仅包含代码与文档，**不包含**本地 Wiki 副本、反编译源码和 ChromaDB 数据。默认数据目录为 `~/桌面/MinecraftFile/`，查询前需自行准备本地数据；工具全程离线，不联网回答。

## 快速开始（安装到 Hermes）

```bash
cp -r skill                ~/.hermes/skills/minecraft-wiki
cp -r plugin               ~/.hermes/plugins/mc-wiki
cp lib/tool_result_text.py ~/.hermes/lib/tool_result_text.py
cp scripts/*.py            ~/.hermes/bin/
```

- 目录布局按 `~/.hermes` 约定编写：插件从 `parents[2]/lib` 查找共用库，从 `~/.hermes/bin` 调用查询器，安装后需**重启 gateway** 加载新插件。
- 反编译源码目录会自动扫描并选用版本号最新、且 `net/minecraft` 下 Java 文件充足的目录。
- 其他 Agent 运行时只需按对应目录调整复制路径，并确保查询器可访问本地数据目录。

## `mc_wiki` 的 8 个只读模式

插件注册后直接调用只读工具 `mc_wiki`（返回纯文本，不修改本地数据）。中文问题优先用中文查询，找不到时再依据 `wiki_search` 返回的页面名读取英文页面。

| mode | 查什么 | 调用示例 |
| --- | --- | --- |
| `wiki_search` | 在本地 Wiki 副本按关键词检索页面 | `{"mode":"wiki_search","query":"活塞"}` |
| `wiki_read` | 读取指定页面原文，可用 `focus` 截取段落 | `{"mode":"wiki_read","page":"Piston","focus":"时序"}` |
| `source` | 在反编译 Minecraft 源码中搜索类名或方法名 | `{"mode":"source","query":"PistonBaseBlock"}` |
| `announce` | 查询版本更新公告（无 `query` 时列出全部版本） | `{"mode":"announce"}` |
| `techmc` | 查询 TechMC 文档（红石、方块更新、微时序、储电体系） | `{"mode":"techmc","query":"零刻脉冲的更新顺序"}` |
| `library` | 查询自整理建筑库与红石库 | `{"mode":"library","query":"门"}` |
| `skill` | 直接返回 `skill/SKILL.md` 完整查证流程 | `{"mode":"skill"}` |
| `help` | 列出全部模式与推荐查证顺序 | `{"mode":"help"}` |

## 仓库结构

| 目录 | 核心文件 | 用途 |
| --- | --- | --- |
| `skill/` | `SKILL.md` | 查证流程本体（数据源层级、题型路由与实战反模式） |
| `skill/references/` | 36 篇 `.md` | 专题查证模板（跨版本事实、亡灵日烧、附魔、箭猪炮、建筑等） |
| `plugin/` | `__init__.py`、`plugin.yaml` | Hermes 插件 `mc-wiki`，注册只读工具 `mc_wiki` |
| `lib/` | `tool_result_text.py` | 插件共用的返回值包装 |
| `scripts/` | `mc_wiki_lookup.py` 等 5 个脚本 | 查询后端、mcdelta 差异库索引/检索、版本公告与 changelog 索引 |
| `scripts/build/` | 11 个建库脚本 | 知识库同步、ChromaDB 入库、译名表与 TechMC/红石索引维护 |

<details>
<summary><strong>维护者指南：建库脚本与本地数据快照</strong></summary>

### 建库与更新脚本（`scripts/build/`）

| 脚本 | 作用 |
| --- | --- |
| `wiki_sync.py` | 拉取 Minecraft Wiki（首次全量，后续按 recentchanges 增量 checkpoint） |
| `wiki_weekly_update.py` | 每周增量下载新页、写入 `Wiki/pages/` 并追加至 `minecraft_wiki_v3` |
| `_chroma_ingest_inner.py` | ChromaDB 入库内核，按内容哈希去重，支持幂等重跑 |
| `wiki_backfill_manual.py` / `wiki_backfill_now.py` | 指定页面或立即补入库 |
| `build_knowledge_base_v3.py` | 从零构建 `minecraft_wiki_v3`（Wiki + 源码 + 译名） |
| `rebuild_minecraft_kb.py` | 重建带中英文语言链的 Wiki 知识库（先临时目录验证再覆盖） |
| `wiki_translation_builder.py` / `build_mc_glossary.py` | 生成早期译名映射与基于官方 `zh_cn.json` 的 `mc_glossary_official.json` |
| `ingest_techmc.py` / `redstone_index.py` | TechMC frontmatter 解析入库与红石文章库索引 |

> ChromaDB 查询与建库须使用带 `chromadb 1.5`、`sentence-transformers` 和 `numpy 2.4` 的专用 venv（如 `~/.hermes/cron/.venv-3.12`），系统 Python 或沙箱无法替代。

### 维护机数据快照参考

| 数据 | 相对路径 | 规模 |
| --- | --- | --- |
| ChromaDB 知识库 | `Base/chroma_db` (`minecraft_wiki_v3`) | 约 18.7 万条 |
| 本地 Wiki 副本 | `Wiki/pages/` | 5.6 万页 |
| 反编译源码 | `src_*` | 9 个版本 |
| TechMC 向量库 / 原文 | `TechMC/kb/chroma_db` (`techmc_v1`) / `TechMC/articles/` | 1186 chunks + 分类 md |
| 建筑库 / 红石库 | `Building/articles/`、`Redstone/articles/`、`Redstone/external/` | 11 类建筑 + 18 类红石 + 44 页 wikitext |
| mcdelta 差异 / 版本公告 | `MC/mcdelta/`、`MC/版本更新公告/` | 9739 条差异 / 449 个版本 |
| 译名表 | `mc_glossary_official.json` | 译名与 Wiki 页索引 |

</details>

## 来源

- Skill 框架源自 [en1r0py1865/minecraft-skill](https://github.com/en1r0py1865/minecraft-skill)，并结合本地数据源与实战经验大幅重写。
- TechMC 文档部分引用 [techmc-wiki/Articles](https://github.com/techmc-wiki/Articles)（CC BY-NC-SA 4.0）。
- Minecraft 及其内容归 Mojang 所有。

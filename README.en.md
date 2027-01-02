# MC Wiki Skill

[简体中文](README.md) · **English**

Offline **Minecraft: Java Edition** knowledge lookup suite bundling the `mc_wiki` plugin, verification workflow Skill, and indexing scripts — built for verifying game mechanics, spawn/drop rules, version deltas, redstone micro-timing, building guides, and TechMC references.

[Verification Skill](skill/SKILL.md) · [Plugin entry](plugin/__init__.py) · [Lookup backend](scripts/mc_wiki_lookup.py)

> **Before you run**: This repository contains code and documentation only — **no** local Wiki dump, decompiled source, or ChromaDB data is included. By default it reads from `~/桌面/MinecraftFile/` and operates completely offline.

## Quick start (Hermes)

```bash
cp -r skill                ~/.hermes/skills/minecraft-wiki
cp -r plugin               ~/.hermes/plugins/mc-wiki
cp lib/tool_result_text.py ~/.hermes/lib/tool_result_text.py
cp scripts/*.py            ~/.hermes/bin/
```

- Paths follow the `~/.hermes` layout: the plugin loads shared helpers from `parents[2]/lib` and invokes lookup scripts in `~/.hermes/bin`. **Restart the gateway** after installation.
- Decompiled source directories are auto-discovered (picking the newest version with sufficient Java files under `net/minecraft`).
- For other agent runtimes, adapt the copy paths accordingly and grant read access to your local data directory.

## The 8 read-only modes of `mc_wiki`

Once registered, call `mc_wiki` directly (read-only plain-text output). For Chinese queries, search in Chinese first and fall back to English page titles returned by `wiki_search` when needed.

| Mode | Purpose | Example call |
| --- | --- | --- |
| `wiki_search` | Search local Wiki pages by keyword | `{"mode":"wiki_search","query":"活塞"}` |
| `wiki_read` | Read a Wiki page (optional `focus` filter) | `{"mode":"wiki_read","page":"Piston","focus":"时序"}` |
| `source` | Search class or method names in decompiled source | `{"mode":"source","query":"PistonBaseBlock"}` |
| `announce` | Query version release notes (omit `query` to list all) | `{"mode":"announce"}` |
| `techmc` | Query TechMC technical docs (redstone, updates, timing) | `{"mode":"techmc","query":"零刻脉冲的更新顺序"}` |
| `library` | Query curated building and redstone libraries | `{"mode":"library","query":"门"}` |
| `skill` | Return the full verification workflow (`skill/SKILL.md`) | `{"mode":"skill"}` |
| `help` | List all modes and recommended lookup order | `{"mode":"help"}` |

## Repository layout

| Directory | Key files | Purpose |
| --- | --- | --- |
| `skill/` | `SKILL.md` | Core verification workflow, source hierarchy, and anti-patterns |
| `skill/references/` | 36 `.md` files | Topic templates (cross-version facts, mob mechanics, enchanting, etc.) |
| `plugin/` | `__init__.py`, `plugin.yaml` | Hermes `mc-wiki` plugin registering the read-only `mc_wiki` tool |
| `lib/` | `tool_result_text.py` | Shared tool result wrapper |
| `scripts/` | `mc_wiki_lookup.py` + 4 scripts | Lookup backend, mcdelta diff search/indexing, release announcement indexers |
| `scripts/build/` | 11 scripts | Wiki sync, ChromaDB ingestion, glossary, and TechMC/redstone index builders |

<details>
<summary><strong>Maintainer guide: build scripts & local data snapshot</strong></summary>

### Ingestion & indexing scripts (`scripts/build/`)

| Script | Role |
| --- | --- |
| `wiki_sync.py` | Syncs Minecraft Wiki (full initial pull, then incremental `recentchanges` with checkpoints) |
| `wiki_weekly_update.py` | Weekly incremental pull into `Wiki/pages/` and `minecraft_wiki_v3` |
| `_chroma_ingest_inner.py` | Content-hash deduplicated ChromaDB ingestion core |
| `wiki_backfill_manual.py` / `wiki_backfill_now.py` | Targeted or immediate backfill ingestion |
| `build_knowledge_base_v3.py` | Builds `minecraft_wiki_v3` from scratch (Wiki + source + glossary) |
| `rebuild_minecraft_kb.py` | Rebuilds bilingual-linked Wiki KB with temp-dir validation |
| `wiki_translation_builder.py` / `build_mc_glossary.py` | Builds translation mappings and `mc_glossary_official.json` from Mojang `zh_cn.json` |
| `ingest_techmc.py` / `redstone_index.py` | TechMC frontmatter ingestion and redstone article indexing |

> ChromaDB queries and builds require a dedicated venv with `chromadb 1.5`, `sentence-transformers`, and `numpy 2.4` (e.g., `~/.hermes/cron/.venv-3.12`).

### Reference local data snapshot

| Dataset | Relative path | Scale |
| --- | --- | --- |
| ChromaDB KB | `Base/chroma_db` (`minecraft_wiki_v3`) | ~187k entries |
| Local Wiki dump | `Wiki/pages/` | 56k pages |
| Decompiled source | `src_*` | 9 versions |
| TechMC KB / articles | `TechMC/kb/chroma_db` (`techmc_v1`) / `TechMC/articles/` | 1,186 chunks + categorized md |
| Building / Redstone libraries | `Building/articles/`, `Redstone/articles/`, `Redstone/external/` | 11 building + 18 redstone categories + 44 wikitext pages |
| mcdelta / announcements | `MC/mcdelta/`, `MC/版本更新公告/` | 9,739 diffs across 449 versions |
| Glossary | `mc_glossary_official.json` | Translations & Wiki page index |

</details>

## Credits

- Skill framework adapted from [en1r0py1865/minecraft-skill](https://github.com/en1r0py1865/minecraft-skill) and extensively rewritten for offline sources.
- TechMC articles partially reference [techmc-wiki/Articles](https://github.com/techmc-wiki/Articles) (CC BY-NC-SA 4.0).
- Minecraft and its content belong to Mojang.

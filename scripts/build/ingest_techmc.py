#!/usr/bin/env python3
"""
TechMC 一次性入库脚本（2026-07-15 建库版）
- 解析 articles/*.md 的 frontmatter (translates, translated-from-revision)
- 归一化到 kb/pages/<lang>/<chapter>/<slug>.md
- 构建 zh_en_mapping.json + index.json
- ChromaDB v3 入库（all-MiniLM-L6-v2，跟 minecraft-wiki-kb 同款）
- 元数据: lang, chapter, slug, title, zh_title(如有), en_title(如有), translates, revision, cc_license
"""
from __future__ import annotations
import os, sys, re, json, hashlib
from pathlib import Path
from datetime import datetime, timezone

# 路径
BASE = Path("/home/rsegordon/桌面/MinecraftFile/TechMC")
SRC  = BASE / "articles"                # git clone 原始
KB   = BASE / "kb"
PAGES = KB / "pages"                    # 归一化
CHROMA = KB / "chroma_db"               # ChromaDB 持久化
LOGS  = KB / "logs"

INDEX_JSON   = KB / "techmc_index.json"
MAP_ZH_EN    = KB / "techmc_zh_en_mapping.json"
MAP_EN_ZH    = KB / "techmc_zh_en_mapping_reverse.json"
INGEST_JSON  = KB / "techmc_ingested.json"
RECENT_JSON  = KB / "techmc_recent_state.json"

# ChromaDB
COLLECTION_NAME = "techmc_v1"
EMBED_MODEL_PATH = "/home/rsegordon/.cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41"

# CC 协议（站点 metadata）
CC_LICENSE = "CC BY-NC-SA 4.0"
SOURCE_REPO = "https://github.com/techmc-wiki/Articles"
SOURCE_SITE = "https://www.techmc.wiki"

# 跳过清单（仅根目录元数据 / 草稿 / 图片）
SKIP_DIRS = {"_Drafts", "img"}
SKIP_ROOT_FILES = {
    "CODE_OF_CONDUCT.zh.md", "CODE_OF_CONDUCT_CN.zh.md",
    "CONTRIBUTING.md", "CONTRIBUTING_CN.md",
    "REVIEWERS.md", "REVIEWERS_CN.zh.md",
    "ROADMAP.md",
    "README.md", "README.zh.md",
    "LICENSE",
    "Preface.zh.md",  # 总序,内容很短,不入 KB 也行
}

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)


def parse_frontmatter(path: Path) -> tuple[dict, str]:
    """解析 .md 的 YAML frontmatter（极简解析：只支持 key: value 单行 + translates 相对路径）"""
    text = path.read_text(encoding="utf-8")
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    fm_raw, body = m.group(1), m.group(2)
    fm = {}
    for line in fm_raw.split("\n"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" in line:
            k, _, v = line.partition(":")
            fm[k.strip()] = v.strip().strip('"').strip("'")
    return fm, body


def extract_title_from_body(body: str, fallback: str) -> str:
    """从 markdown 正文抽首个 # 标题"""
    for line in body.split("\n"):
        line = line.strip()
        if line.startswith("# "):
            return line[2:].strip()
        if line.startswith("#") and not line.startswith("##"):
            return line.lstrip("#").strip()
    return fallback


def normalize_pages(force: bool = False):
    """遍历 articles/, 归一化到 kb/pages/{zh,en}/<chapter>/<slug>.md"""
    if not force and PAGES.exists():
        existing = list(PAGES.rglob("*.md"))
        if existing:
            print(f"[skip] pages/ 已存在 {len(existing)} 个文件, 不重跑（删 kb/pages/ 才重跑）")
            return
    if PAGES.exists() and force:
        import shutil
        shutil.rmtree(PAGES)
    PAGES.mkdir(parents=True, exist_ok=True)

    n_zh = n_en = 0
    skipped_files = []
    for md in sorted(SRC.rglob("*.md")):
        rel = md.relative_to(SRC)
        # 跳过顶层元数据
        if str(rel) in SKIP_ROOT_FILES:
            continue
        # 跳过特定目录
        if rel.parts[0] in SKIP_DIRS:
            continue
        # chapter: 用 完整父目录路径, 避免 Twisuki/10 和 Molforte/10 冲突
        # 例: articles/SlimeTech/Twisuki/10.en.md → chapter = "SlimeTech/Twisuki"
        if len(rel.parts) >= 2:
            chapter = "/".join(rel.parts[:-1])
        else:
            chapter = "_root"

        # 解析 lang
        if md.name.endswith(".zh.md"):
            lang = "zh"
            base = md.name[:-6]   # 去 .zh.md (6 chars)
        elif md.name.endswith(".en.md"):
            lang = "en"
            base = md.name[:-6]   # 去 .en.md (6 chars)
        else:
            # 根目录的纯 .md(应该都被 SKIP_ROOT_FILES 干掉了)
            skipped_files.append(str(rel))
            continue

        out_dir = PAGES / lang / chapter
        out_dir.mkdir(parents=True, exist_ok=True)
        # 保留 lang 后缀在文件名里, 避免不同 lang 文件重名时冲突, 也方便 mapping 路径定位
        out_path = out_dir / f"{base}.{lang}.md"

        fm, body = parse_frontmatter(md)
        # title 优先: 原始 frontmatter 的 chapter-title (en) 或 chapter-title 本身就是英文标题
        # 否则从正文首个 # 抽(中文就是中文, 英文就是英文)
        if "chapter-title" in fm:
            title = fm["chapter-title"]
        elif "intro-title" in fm:
            title = fm["intro-title"]
        else:
            title = extract_title_from_body(body, base)

        kb_fm_lines = [
            "---",
            f"title: {json.dumps(title, ensure_ascii=False)}",
            f"slug: {json.dumps(base, ensure_ascii=False)}",
            f"chapter: {chapter}",
            f"lang: {lang}",
            f"source_repo: {SOURCE_REPO}",
            f"source_path: {json.dumps(str(rel), ensure_ascii=False)}",
            f"cc_license: {CC_LICENSE}",
        ]
        if "translates" in fm:
            kb_fm_lines.append(f"translates: {fm['translates']}")
        if "translated-from-revision" in fm:
            kb_fm_lines.append(f"revision: {fm['translated-from-revision']}")
        if "chapter-title" in fm and fm["chapter-title"] != title:
            kb_fm_lines.append(f"original_chapter_title: {json.dumps(fm['chapter-title'], ensure_ascii=False)}")

        kb_fm_lines.append("---")
        kb_text = "\n".join(kb_fm_lines) + "\n" + body
        out_path.write_text(kb_text, encoding="utf-8")

        if lang == "zh":
            n_zh += 1
        else:
            n_en += 1

    print(f"[normalize] zh={n_zh} en={n_en}  total={n_zh + n_en}")
    if skipped_files:
        print(f"  skipped (non-zh/en): {len(skipped_files)}")
        for s in skipped_files[:5]:
            print(f"    {s}")


def build_mappings():
    """扫 pages/, 建 zh↔en 映射
    策略: 读每个 en 页的 frontmatter `translates` 字段(相对**原始仓**的路径) + source_path
    """
    zh2en = {}
    en2zh = {}
    skipped_no_translates = []

    for en_path in sorted((PAGES / "en").rglob("*.md")):
        text = en_path.read_text(encoding="utf-8")
        # 抽 source_path (相对原仓根)
        m_src = re.search(r"^source_path:\s*(\S+)", text, re.MULTILINE)
        if not m_src:
            skipped_no_translates.append(f"{en_path} (no source_path)")
            continue
        en_source_rel = m_src.group(1).strip().strip('"').strip("'")
        # 反推: en 在原仓的路径 = articles/<en_source_rel>
        # en_source_rel 形如 "MicroTiming/README.en.md"
        en_dir_in_repo = str(Path(en_source_rel).parent)  # e.g. "MicroTiming"

        # 抽 translates (相对 en 在原仓的位置)
        m_tr = re.search(r"^translates:\s*(\S+)", text, re.MULTILINE)
        if not m_tr:
            skipped_no_translates.append(f"{en_path} (no translates)")
            continue
        translates_raw = m_tr.group(1).strip().strip('"').strip("'")
        # translates 形如 "./README.zh.md" 或 "../其他文件.zh.md"
        # 拼成原仓绝对路径(已在仓库根下)
        zh_in_repo = str(Path(en_dir_in_repo) / translates_raw)
        # PAGES 里 normalize 保留 lang 后缀, 仓库路径(形如 MicroTiming/README.zh.md)
        # 直接对应 PAGES/zh/MicroTiming/README.zh.md
        zh_in_pages = f"zh/{zh_in_repo}"
        en_in_pages = str(en_path.relative_to(PAGES))

        # 验证文件存在
        if not (PAGES / zh_in_pages).exists():
            skipped_no_translates.append(f"{en_path} → {zh_in_pages} (not found)")
            continue

        zh2en[zh_in_pages] = en_in_pages
        en2zh[en_in_pages] = zh_in_pages

    MAP_ZH_EN.write_text(json.dumps(zh2en, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    MAP_EN_ZH.write_text(json.dumps(en2zh, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")

    print(f"[mapping] zh→en: {len(zh2en)}  en→zh: {len(en2zh)}  skipped: {len(skipped_no_translates)}")
    if skipped_no_translates:
        for s in skipped_no_translates[:5]:
            print(f"  skip: {s}")


def build_index():
    """扫所有 pages/, 建总索引"""
    pages = []
    for md in sorted(PAGES.rglob("*.md")):
        rel = str(md.relative_to(PAGES))
        text = md.read_text(encoding="utf-8")
        fm_match = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
        meta = {}
        if fm_match:
            for line in fm_match.group(1).split("\n"):
                if ":" in line:
                    k, _, v = line.partition(":")
                    meta[k.strip()] = v.strip().strip('"').strip("'")
        pages.append({
            "path": rel,
            "lang": meta.get("lang"),
            "chapter": meta.get("chapter"),
            "slug": meta.get("slug"),
            "title": meta.get("title"),
            "translates": meta.get("translates"),
            "revision": meta.get("revision"),
            "size_bytes": md.stat().st_size,
        })
    INDEX_JSON.write_text(json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[index] {len(pages)} pages → {INDEX_JSON}")
    zh = sum(1 for p in pages if p["lang"] == "zh")
    en = sum(1 for p in pages if p["lang"] == "en")
    print(f"  zh: {zh}  en: {en}")


def chunk_markdown(body: str, max_chars: int = 1500, overlap: int = 200) -> list[str]:
    """简单分块: 按 ## 切, 再按 max_chars 切, 保 overlap"""
    # 先按二级标题切
    sections = re.split(r"(?m)(?=^## )", body)
    chunks = []
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        if len(sec) <= max_chars:
            chunks.append(sec)
        else:
            # 长了再按句切
            for i in range(0, len(sec), max_chars - overlap):
                chunks.append(sec[i:i + max_chars])
    return [c.strip() for c in chunks if c.strip()]


def ingest_chromadb():
    """ChromaDB 入库: 只入 zh(用户用中文问) + en 一起入, metadata 标注 lang"""
    import chromadb
    from sentence_transformers import SentenceTransformer

    # 加载 model
    model_path = EMBED_MODEL_PATH
    if not Path(model_path).exists():
        # 兜底: 让 sentence-transformers 自己下
        model_path = "all-MiniLM-L6-v2"
    model = SentenceTransformer(model_path)

    client = chromadb.PersistentClient(path=str(CHROMA))
    # 删除已有同名 collection
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    coll = client.create_collection(
        COLLECTION_NAME,
        metadata={"description": "TechMC Wiki (Graduate Texts in Minecraft), CC BY-NC-SA 4.0"},
    )

    ingested = []
    next_id = 0

    # 扫所有 pages,逐篇分块入库
    all_pages = sorted(PAGES.rglob("*.md"))
    print(f"[ingest] {len(all_pages)} pages to process")

    for md in all_pages:
        rel = str(md.relative_to(PAGES))
        text = md.read_text(encoding="utf-8")
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.DOTALL)
        if not m:
            continue
        fm_raw, body = m.group(1), m.group(2)
        meta_base = {}
        for line in fm_raw.split("\n"):
            if ":" in line:
                k, _, v = line.partition(":")
                meta_base[k.strip()] = v.strip().strip('"').strip("'")

        chunks = chunk_markdown(body)
        if not chunks:
            continue

        # embedding 一次性算
        embeddings = model.encode(chunks, show_progress_bar=False).tolist()

        ids = []
        docs = []
        metas = []
        for i, chunk in enumerate(chunks):
            cid = f"{next_id:06d}"
            next_id += 1
            ids.append(cid)
            docs.append(chunk)
            metas.append({
                **meta_base,
                "chunk_index": i,
                "chunk_count": len(chunks),
                "source_page": rel,
            })

        coll.add(ids=ids, documents=docs, embeddings=embeddings, metadatas=metas)
        ingested.append({"path": rel, "chunks": len(chunks)})

    INGEST_JSON.write_text(json.dumps({"ingested": ingested, "total_chunks": next_id}, ensure_ascii=False, indent=2), encoding="utf-8")
    RECENT_JSON.write_text(json.dumps({
        "last_ingest_ts": datetime.now(timezone.utc).isoformat(),
        "collection": COLLECTION_NAME,
        "total_chunks": next_id,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[ingest] done: {next_id} chunks from {len(ingested)} pages")


def main():
    print("=" * 60)
    print("TechMC KB 建库 (2026-07-15)")
    print("=" * 60)
    # 默认不强制重建（删 pages/ 才重跑）
    force = "--force" in sys.argv
    normalize_pages(force=force)
    build_mappings()
    build_index()
    ingest_chromadb()
    print("=" * 60)
    print("ALL DONE")
    print("=" * 60)


if __name__ == "__main__":
    main()
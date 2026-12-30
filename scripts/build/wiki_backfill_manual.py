#!/home/rsegordon/.hermes/cron/.venv-3.12/bin/python3
"""一次性脚本：手动补入库

2026-08-10 更新: 同 wiki_weekly_update 一样用 .venv-3.12，
内嵌 subprocess 也从 hermes-agent venv 改为 CHROMA_VENV_PY。
"""

import os, sys, json, urllib.parse, subprocess, tempfile

WIKI_DIR = "/home/rsegordon/桌面/MinecraftFile"
PAGES_DIR = os.path.join(WIKI_DIR, "Wiki", "pages")
DB_DIR = os.path.join(WIKI_DIR, "Base", "chroma_db")
INNER = "/home/rsegordon/.hermes/cron/scripts/_chroma_ingest_inner.py"
CHROMA_COLLECTION = "minecraft_wiki_v3"
CHROMA_VENV_PY = "/home/rsegordon/.hermes/cron/.venv-3.12/bin/python3"  # 唯一可用 venv


def log(msg):
    print(f"[{msg}]", flush=True)


def main():
    log("========== 手动补入库开始 ==========")
    import chromadb
    client = chromadb.PersistentClient(path=DB_DIR)
    col = client.get_or_create_collection(CHROMA_COLLECTION)

    # 拉 ChromaDB 所有 en 语言的 page 字段（分批）
    chroma_pages = set()
    offset = 0
    batch = 5000
    while True:
        r = col.get(where={"lang": "en"}, include=["metadatas"], limit=batch, offset=offset)
        if not r["ids"]:
            break
        for m in r["metadatas"]:
            chroma_pages.add(m.get("page"))
        offset += len(r["ids"])
        if len(r["ids"]) < batch:
            break

    disk_files = [f for f in os.listdir(PAGES_DIR) if f.endswith(".txt")]
    disk_pages = set(f[:-4].replace("_", " ") for f in disk_files)
    missing = disk_pages - chroma_pages

    log(f"ChromaDB en pages: {len(chroma_pages)}, 磁盘 pages: {len(disk_pages)}, 待补入: {len(missing)}")

    if not missing:
        log("无需补入，全部已同步")
        return 0

    # 反推 inner.py 期望的 title（unquote 文件名）
    to_ingest = []
    for f in disk_files:
        pn = f[:-4].replace("_", " ")
        if pn in missing:
            to_ingest.append(urllib.parse.unquote(f[:-4]))
    log(f"实际要喂 inner.py 的 title 数: {len(to_ingest)}")

    to_ingest = [t for t in to_ingest if t.strip()]
    log(f"过滤空白 title 后: {len(to_ingest)}")

    bsz = 3000
    total_added = 0
    for i in range(0, len(to_ingest), bsz):
        batch_idx = i // bsz + 1
        batch_titles = to_ingest[i:i + bsz]
        fd, tp = tempfile.mkstemp(suffix='.json', prefix='wiki_backfill_')
        os.close(fd)
        try:
            with open(tp, "w", encoding="utf-8") as bf:
                json.dump(batch_titles, bf, ensure_ascii=False)
            r = subprocess.run(
                [CHROMA_VENV_PY, INNER, "--file", tp],
                capture_output=True, text=True, timeout=1800,
            )
            for line in r.stderr.split("\n"):
                if "added" in line:
                    log(f"  补入库批次 {batch_idx}: {line.strip()}")
                    break
            if r.returncode != 0:
                log(f"  补入库批次 {batch_idx} 失败 (rc={r.returncode}): {r.stderr[:300]}")
        finally:
            try:
                os.unlink(tp)
            except Exception:
                pass

    log("========== 手动补入库完成 ==========")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
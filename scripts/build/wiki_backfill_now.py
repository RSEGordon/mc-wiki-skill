"""独立补入库：只跑主脚本末尾那段兜底逻辑，不碰 fetch。

和 wiki_weekly_update.py 里的补入库段逐行一致（含同样的反推公式和分批参数），
唯一区别是不经过主流程。断点靠 inner.py 自带的 dedupe，重复跑不会双份。

跑法：nohup /home/rsegordon/.hermes/cron/.venv-3.12/bin/python3 \
        /tmp/backfill_now.py >> /home/rsegordon/桌面/MinecraftFile/wiki_backfill.log 2>&1 &
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.parse

import chromadb

DB_DIR = "/home/rsegordon/桌面/MinecraftFile/Base/chroma_db"
PAGES_DIR = "/home/rsegordon/桌面/MinecraftFile/Wiki/pages"
COLL = "minecraft_wiki_v3"
CHROMA_VENV_PY = "/home/rsegordon/.hermes/cron/.venv-3.12/bin/python3"
INNER = "/home/rsegordon/.hermes/cron/scripts/_chroma_ingest_inner.py"
BATCH = 3000


def log(msg):
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)


def main():
    client = chromadb.PersistentClient(path=DB_DIR)
    col = client.get_or_create_collection(COLL)
    log(f"ChromaDB 总 chunks: {col.count()}")

    chroma_pages = set()
    offset, batch = 0, 5000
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

    to_ingest = []
    for f in disk_files:
        pn = f[:-4].replace("_", " ")
        if pn in missing:
            to_ingest.append(urllib.parse.unquote(f[:-4]))
    to_ingest = [t for t in to_ingest if t.strip()]
    log(f"实际要喂 inner.py 的 title 数: {len(to_ingest)}")

    if not to_ingest:
        log("无需补入，全部已同步")
        return

    total_added = 0
    t0 = time.time()
    for i in range(0, len(to_ingest), BATCH):
        idx = i // BATCH + 1
        titles = to_ingest[i:i + BATCH]
        fd, tp = tempfile.mkstemp(suffix='.json', prefix='wiki_backfill_')
        os.close(fd)
        try:
            with open(tp, "w", encoding="utf-8") as bf:
                json.dump(titles, bf, ensure_ascii=False)
            r = subprocess.run([CHROMA_VENV_PY, INNER, "--file", tp],
                               capture_output=True, text=True, timeout=1800)
            added = None
            for line in r.stderr.split("\n"):
                if "added" in line:
                    log(f"  批次 {idx}/{((len(to_ingest)-1)//BATCH)+1}: {line.strip()}")
                    try:
                        added = int(line.split("added")[1].split()[0])
                    except Exception:
                        pass
                    break
            if added:
                total_added += added
            if r.returncode != 0:
                log(f"  批次 {idx} 失败 (rc={r.returncode}): {r.stderr[:300]}")
        finally:
            try:
                os.unlink(tp)
            except Exception:
                pass
        if idx % 5 == 0:
            el = time.time() - t0
            log(f"  --- 进度 {idx} 批，累计新增 {total_added}，已用 {el/60:.1f} 分钟 ---")

    log(f"========== 补入库完成，累计新增 {total_added} chunks，总耗时 {(time.time()-t0)/60:.1f} 分钟 ==========")


if __name__ == "__main__":
    main()

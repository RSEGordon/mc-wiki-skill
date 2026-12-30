#!/home/rsegordon/.hermes/cron/.venv-3.12/bin/python3
"""
MC Wiki ChromaDB 入库脚本（独立进程版本）
2026-08-10 venv 路径统一：只走 ~/.hermes/cron/.venv-3.12 (chromadb 1.5 + st 5.3 + numpy 2.4)
hermes-agent venv 没有 chromadb，老 PY312_SITE 共享路径已废弃。
调用方必须用 sys.executable 派生当前 python（venv 已自带），所以这里不再做 sys.path 兼容。
"""
import sys, os, json, re, hashlib

import chromadb
from sentence_transformers import SentenceTransformer

WIKI_DIR = "/home/rsegordon/桌面/MinecraftFile"
PAGES_DIR = os.path.join(WIKI_DIR, "Wiki", "pages")
DB_DIR = os.path.join(WIKI_DIR, "Base", "chroma_db")
ZH_MAP_FILE = os.path.join(WIKI_DIR, "wiki_zh_en_mapping.json")
CHECKPOINT = os.path.join(WIKI_DIR, "wiki_ingested_v3.json")
CHROMA_COLLECTION = "minecraft_wiki_v3"

def log(msg):
    print(f"[CHROMA] {msg}", file=sys.stderr)

def safe_filename(title):
    s = title.replace("/", "_").replace("\\", "_")
    s = "".join(c if c.isalnum() or c in " _-." else "_" for c in s)
    return s[:200] + ".txt"

def file_hash(filepath):
    try:
        with open(filepath, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()
    except:
        return None

def strip_wiki(text):
    text = re.sub(r'\[\[([^\]|]+)(\|[^\]]+)?\]\]', r'\1', text)
    text = re.sub(r'\{\{[^}]*\}\}', '', text)
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r"'{2,}", '', text)
    text = re.sub(r'\[https?://[^\]]+\]', '', text)
    text = re.sub(r'\[\[File:[^\]]+\]\]', '', text)
    text = re.sub(r'\[\[Image:[^\]]+\]\]', '', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

def chunk_text(text, chunk_size=400, overlap=40):
    if len(text) <= chunk_size:
        return [text] if len(text.strip()) > 30 else []
    chunks, start = [], 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += chunk_size - overlap
    return chunks

def load_checkpoint():
    if os.path.exists(CHECKPOINT):
        try:
            return set(json.load(open(CHECKPOINT))["ingested"])
        except:
            pass
    return set()

def save_checkpoint(ingested):
    with open(CHECKPOINT, "w") as f:
        json.dump({"ingested": sorted(list(ingested))}, f)

ZH_MAP = {}
if os.path.exists(ZH_MAP_FILE):
    try:
        ZH_MAP = json.load(open(ZH_MAP_FILE, encoding="utf-8"))
    except:
        pass

def extract_lang_links(wikitext):
    links = re.findall(r'\[\[([a-z]{2,3}):([^\]]+)\]\]', wikitext)
    result = {}
    for lang, title in links:
        if lang in ("zh", "ja", "ko", "fr", "de", "es", "it", "ru", "pl", "pt", "uk"):
            result[lang] = title.strip()
    return result

def get_zh_title(en_title, lang_links):
    if 'zh' in lang_links:
        return lang_links['zh']
    if 'zh-cn' in lang_links:
        return lang_links['zh-cn']
    # 防御：老格式映射值可能是 str（merge_translation_map 早期逻辑 bug），
    # dict.get("zh_title", "") 会 AttributeError，统一 fallback
    val = ZH_MAP.get(en_title, {})
    if isinstance(val, dict):
        return val.get("zh_title", "")
    return ""

def chroma_pages_in_db(client):
    """ChromaDB 里真正存在的 lang=en page 集合。

    2026-11-29 加：checkpoint 和实际库会脱节 —— checkpoint 记着 103659 页「已入」，
    但库里只有 49300 页，差五万多。旧 dedupe 只看 checkpoint，那五万页永远进不去，
    而补入库每次都报「nothing new to ingest」，看起来正常其实空转。
    checkpoint 只记「喂过」，不记「真入成功」，所以必须拿库本身当准。

    补入库要分几十批，每批都是一个新进程，每批重拉 41 万条 metadata 要一分钟。
    结果缓存到文件，600 秒内复用（一批 3000 页大约几十秒，所以同一轮里基本全命中）。
    """
    import time as _t
    cache = os.path.join(os.path.dirname(CHECKPOINT), ".chroma_en_pages_cache.json")
    try:
        if os.path.exists(cache) and (_t.time() - os.path.getmtime(cache)) < 600:
            data = json.load(open(cache, encoding="utf-8"))
            log(f"库内 en pages 用缓存: {len(data)}")
            return set(data)
    except Exception:
        pass

    try:
        col = client.get_or_create_collection(CHROMA_COLLECTION)
        pages = set()
        offset, batch = 0, 5000
        while True:
            r = col.get(where={"lang": "en"}, include=["metadatas"], limit=batch, offset=offset)
            if not r["ids"]:
                break
            for m in r["metadatas"]:
                pages.add(m.get("page"))
            offset += len(r["ids"])
            if len(r["ids"]) < batch:
                break
        try:
            json.dump(sorted(p for p in pages if p), open(cache, "w", encoding="utf-8"),
                      ensure_ascii=False)
        except Exception:
            pass
        return pages
    except Exception as e:
        log(f"查 ChromaDB 现有 pages 失败，退回只看 checkpoint: {e}")
        return None


def ingest(updated_titles, client, model):
    ingested = load_checkpoint()
    db_pages = chroma_pages_in_db(client)

    if db_pages is None:
        # 查不到库就按老逻辑走，别把重复的硬塞进去
        to_ingest = [t for t in updated_titles if safe_filename(t)[:-4] not in ingested]
    else:
        # 准绳是库：checkpoint 说有但库里没有的，说明当时没真入成功，要重入。
        db_norm = {p.replace("_", " ") if p else "" for p in db_pages}
        to_ingest = []
        for t in updated_titles:
            key = safe_filename(t)[:-4]
            in_db = key.replace("_", " ") in db_norm
            if in_db:
                continue          # 库里真有，跳过
            to_ingest.append(t)   # 库里没有，不管 checkpoint 怎么说都重入

    if not to_ingest:
        log(f"nothing new to ingest（checkpoint {len(ingested)} 条，库内 en pages {len(db_pages) if db_pages is not None else '?'}）")
        return

    col = client.get_or_create_collection(CHROMA_COLLECTION)
    existing_count = col.count()
    log(f"current={existing_count}, new={len(to_ingest)}")

    ids, texts, metas, embeds = [], [], [], []
    for title in to_ingest:
        fname = safe_filename(title)
        fpath = os.path.join(PAGES_DIR, fname)
        if not os.path.exists(fpath):
            continue
        try:
            raw = open(fpath, encoding="utf-8").read()
        except:
            continue

        page_name = fname[:-4].replace("_", " ")
        lang_links = extract_lang_links(raw)
        cleaned = strip_wiki(raw)
        chunks = chunk_text(cleaned)
        zh_title = get_zh_title(lang_links.get('en') or page_name, lang_links)

        for i, chunk in enumerate(chunks):
            chunk_id = hashlib.md5(f"{fname}:{i}:{page_name}".encode()).hexdigest()[:16]
            ids.append(f"wiki_{chunk_id}")
            texts.append(chunk)
            metas.append({
                "source": "minecraft_wiki",
                "page": page_name,
                "title": title,
                "zh_title": zh_title,
                "lang": "en",
                "chunk_idx": i,
                "total_chunks": len(chunks),
                **{f"lang_{k}": v for k, v in lang_links.items()},
            })
            embeds.append(model.encode(chunk).tolist())

        ingested.add(fname[:-4])

        if len(ids) >= 50:
            col.upsert(ids=ids, documents=texts, metadatas=metas, embeddings=embeds)
            ids, texts, metas, embeds = [], [], [], []

    if ids:
        col.upsert(ids=ids, documents=texts, metadatas=metas, embeddings=embeds)

    try:
        col.delete(where={"lang": {"$ne": "en"}})
    except:
        pass

    save_checkpoint(ingested)
    new_count = col.count()
    log(f"{existing_count} -> {new_count} (added {new_count - existing_count})")

def main():
    # 支持两种传参方式：
    #   1. python3 _chroma_ingest_inner.py '<json list>'
    #   2. python3 _chroma_ingest_inner.py --file <path_to_json_file>
    # 方式 2 用于 title 数量超过 OS 命令行长度限制时（11428+ title 时会触发 Argument list too long）
    if len(sys.argv) >= 3 and sys.argv[1] == "--file":
        try:
            updated_titles = json.load(open(sys.argv[2]))
        except Exception as e:
            print(f"Failed to read titles file {sys.argv[2]}: {e}", file=sys.stderr)
            sys.exit(1)
    elif len(sys.argv) >= 2:
        try:
            updated_titles = json.loads(sys.argv[1])
        except Exception as e:
            print(f"Failed to parse titles from argv: {e}", file=sys.stderr)
            sys.exit(1)
    else:
        print("Usage: _chroma_ingest_inner.py '<json list>' OR _chroma_ingest_inner.py --file <path>", file=sys.stderr)
        sys.exit(1)

    if not updated_titles:
        log("no titles to ingest")
        sys.exit(0)

    log(f"Connecting to ChromaDB, {len(updated_titles)} pages to ingest...")
    client = chromadb.PersistentClient(path=DB_DIR)
    log("Loading embedding model...")
    # 离线加载本地缓存模型（避开 huggingface.co 网络访问，本地缓存目录可能因网络/SNI 被代理拦截）
    LOCAL_MODEL_PATH = "/home/rsegordon/.cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
    model = SentenceTransformer(LOCAL_MODEL_PATH)
    log("Embedding model loaded")
    ingest(updated_titles, client, model)
    log("Done")

if __name__ == "__main__":
    main()

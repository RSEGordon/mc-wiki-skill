"""
MC Wiki Sync - 全量+增量双轨脚本
逻辑：
  1. 第一次：无 checkpoint → 全量多线程同步 (所有 49747 页)
     → 完成后记录 last_sync 时间戳
  2. 第二次：有 checkpoint 但无 last_sync → 基于当前时间往前推1天做增量
  3. 第三次起：有 last_sync → recentchanges 增量
"""
import os, sys, time, json, hashlib, re, subprocess, concurrent.futures
from datetime import datetime, timedelta
from threading import Lock

WIKI_DIR    = "/home/rsegordon/桌面/MinecraftFile/Wiki"
PAGES_DIR   = os.path.join(WIKI_DIR, "pages")
CHECKPOINT  = os.path.join(WIKI_DIR, "wiki_ingested_v3.json")
SYNC_META   = os.path.join(WIKI_DIR, "wiki_sync_meta.json")
DB_DIR      = "/home/rsegordon/桌面/MinecraftFile/Base/chroma_db"
LOG_FILE    = os.path.join(WIKI_DIR, "wiki_sync.log")
ZH_MAP_FILE = os.path.join(WIKI_DIR, "wiki_zh_en_mapping.json")
MCID_FILE   = os.path.join(WIKI_DIR, "mcid_lang_EA.json")
MCID_DICT   = {}
WORKERS     = 20
REQUEST_DELAY = 0.1

CHROMA_COLLECTION = "minecraft_wiki_v3"
CHROMA_AVAILABLE = False
try:
    import chromadb
    from sentence_transformers import SentenceTransformer
    CHROMA_AVAILABLE = True
except ImportError:
    pass

def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def curl_get(url, timeout=30):
    try:
        r = subprocess.run(
            ["curl", "-sL", "--max-time", str(timeout),
             "-H", "User-Agent: Mozilla/5.0",
             "-H", "Accept: application/json", url],
            capture_output=True, text=True, timeout=timeout + 5
        )
        return r.stdout if r.returncode == 0 else None
    except:
        return None

def load_mcid():
    global MCID_DICT
    if os.path.exists(MCID_FILE):
        try:
            data = json.load(open(MCID_FILE, encoding="utf-8"))
            for item in data:
                en  = item.get("b", "").strip()
                en2 = item.get("e", "").strip()
                zh  = item.get("c", "").strip()
                if en and zh:
                    MCID_DICT[en] = zh
                if en2 and en2 != en and zh:
                    MCID_DICT[en2] = zh
            log(f"MCID loaded: {len(MCID_DICT)} entries")
        except Exception as e:
            log(f"MCID error: {e}")

def safe_filename(title):
    s = title.replace("/", "_").replace("\\", "_")
    s = "".join(c if c.isalnum() or c in " _-." else "_" for c in s)
    return s[:200] + ".txt"

def file_hash(filepath):
    try:
        with open(filepath, 'rb') as f:
            return hashlib.md5(f.read()).hexdigest()
    except:
        return None

def get_page_content(title):
    encoded = title.replace(" ", "_").replace("/", "_")
    import urllib.parse
    url = f"https://minecraft.wiki/api.php?action=parse&page={urllib.parse.quote(title, safe='')}&format=json&prop=wikitext"
    data = curl_get(url)
    if not data:
        return None
    try:
        jd = json.loads(data)
        return jd.get("parse", {}).get("wikitext", {}).get("*", "")
    except:
        return None

def get_recent_changes_since(since_iso, until_iso=None):
    all_titles = set()
    rccontinue = None
    page = 0
    if until_iso is None:
        until_iso = datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
    while True:
        page += 1
        import urllib.parse
        base_params = f"action=query&list=recentchanges&rclimit=500&rcprop=title|timestamp|ids|type&format=json&rcstart={urllib.parse.quote(until_iso, safe='')}&rcend={urllib.parse.quote(since_iso, safe='')}"
        url = f"https://minecraft.wiki/api.php?{base_params}"
        if rccontinue:
            url += f"&rccontinue={urllib.parse.quote(rccontinue, safe='')}"
        data = curl_get(url)
        if not data:
            break
        try:
            jd = json.loads(data)
            changes = jd.get("query", {}).get("recentchanges", [])
            if not changes:
                break
            for c in changes:
                t = c["title"]
                if not t.startswith("Category:") and not t.startswith("User:") and not t.startswith("File:"):
                    all_titles.add(t)
            cont = jd.get("continue", {})
            rccontinue = cont.get("rccontinue")
            if not rccontinue:
                break
            time.sleep(REQUEST_DELAY)
        except:
            break
        if page % 10 == 0:
            log(f"  recentchanges page {page}, total titles: {len(all_titles)}")
    log(f"Recentchanges: {len(all_titles)} changed pages from {since_iso} to {until_iso}")
    return all_titles

_stats = {"checked": 0, "updated": 0, "failed": 0, "unchanged": 0}
_lock = Lock()

def sync_one_page(title):
    global _stats
    fname = safe_filename(title)
    fpath = os.path.join(PAGES_DIR, fname)
    live = get_page_content(title)
    if live is None:
        with _lock:
            _stats["failed"] += 1
        return "failed"
    live_hash = hashlib.md5(live.encode()).hexdigest()
    local_exists = os.path.exists(fpath)
    local_hash = file_hash(fpath) if local_exists else None
    if local_exists and local_hash == live_hash:
        with _lock:
            _stats["unchanged"] += 1
        return "unchanged"
    with open(fpath, "w", encoding="utf-8") as f:
        f.write(live)
    with _lock:
        _stats["updated"] += 1
    return "updated"

def sync_all_pages():
    log(f"========== Full sync START (workers={WORKERS}) ==========")
    files = [f[:-4].replace("_", " ") for f in os.listdir(PAGES_DIR) if f.endswith(".txt")]
    log(f"Total local pages: {len(files)}")
    global _stats
    _stats = {"checked": 0, "updated": 0, "failed": 0, "unchanged": 0}
    updated_pages = []
    failed_pages = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = {executor.submit(sync_one_page, title): title for title in files}
        done = 0
        for future in concurrent.futures.as_completed(futures):
            title = futures[future]
            result = future.result()
            done += 1
            if result == "updated":
                updated_pages.append(title)
            elif result == "failed":
                failed_pages.append(title)
            if done % 1000 == 0:
                log(f"  Progress: {done}/{len(files)}, updated={_stats['updated']}, unchanged={_stats['unchanged']}, failed={_stats['failed']}")
    log(f"Full sync DONE: {len(files)} checked, {_stats['updated']} updated, {_stats['unchanged']} unchanged, {_stats['failed']} failed")
    return updated_pages, failed_pages

def sync_recent(target_titles):
    log(f"========== Incremental sync START ({len(target_titles)} pages) ==========")
    global _stats
    _stats = {"checked": 0, "updated": 0, "failed": 0, "unchanged": 0}
    updated_pages = []
    failed_pages = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = {executor.submit(sync_one_page, title): title for title in target_titles}
        done = 0
        for future in concurrent.futures.as_completed(futures):
            title = futures[future]
            result = future.result()
            done += 1
            if result == "updated":
                updated_pages.append(title)
            elif result == "failed":
                failed_pages.append(title)
            if done % 200 == 0:
                log(f"  Progress: {done}/{len(target_titles)}, updated={_stats['updated']}")
    log(f"Incremental sync DONE: {len(target_titles)} checked, {_stats['updated']} updated, {_stats['unchanged']} unchanged, {_stats['failed']} failed")
    return updated_pages, failed_pages

def mark_ingested(titles):
    data = {"ingested": []}
    if os.path.exists(CHECKPOINT):
        try:
            data = json.load(open(CHECKPOINT))
        except:
            pass
    ingested = set(data.get("ingested", []))
    for t in titles:
        ingested.add(t)
    data["ingested"] = sorted(list(ingested))
    with open(CHECKPOINT, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    log(f"Checkpoint: now {len(ingested)} entries")

def update_sync_meta(sync_type="full"):
    meta = {
        "last_sync": datetime.utcnow().isoformat() + "Z",
        "mode": sync_type
    }
    with open(SYNC_META, "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

def strip_wiki(text):
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'\{\{[^}]*\}\}', '', text)
    text = re.sub(r'\[\[([^\]|]+)(\|[^\]]+)?\]\]', r'\1', text)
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
        chunk = text[start:start+chunk_size].strip()
        if chunk:
            chunks.append(chunk)
        start += chunk_size - overlap
    return chunks

def ingest_pages(titles):
    if not CHROMA_AVAILABLE:
        return 0
    try:
        client = chromadb.PersistentClient(path=DB_DIR)
        col = client.get_or_create_collection(CHROMA_COLLECTION)
        model = SentenceTransformer('all-MiniLM-L6-v2')
    except Exception as e:
        log(f"ChromaDB init error: {e}")
        return 0
    existing_ids = set()
    try:
        ex = col.get(limit=1000000)
        for eid in ex.get('ids', []):
            existing_ids.add(eid)
    except:
        pass
    ids, texts, metas, embeds = [], [], [], []
    total = 0
    for title in titles:
        fname = safe_filename(title)
        fpath = os.path.join(PAGES_DIR, fname)
        if not os.path.exists(fpath):
            continue
        try:
            raw = open(fpath, encoding='utf-8').read()
        except:
            continue
        page_name = fname[:-4].replace("_", " ")
        cleaned = strip_wiki(raw)
        chunks = chunk_text(cleaned)
        for i, chunk in enumerate(chunks):
            chunk_id = hashlib.md5(f'{fname}:{i}:{page_name}'.encode()).hexdigest()[:16]
            wid = f'wiki_{chunk_id}'
            if wid in existing_ids:
                continue
            ids.append(wid)
            texts.append(chunk)
            metas.append({'source': 'minecraft_wiki', 'page': page_name, 'title': title, 'chunk_idx': i, 'total_chunks': len(chunks)})
            emb = model.encode(chunk).tolist()
            embeds.append(emb)
        if len(ids) >= 50:
            col.upsert(ids=ids, documents=texts, metadatas=metas, embeddings=embeds)
            total += len(ids)
            log(f"  ingested {len(ids)} chunks (total: {total})")
            ids, texts, metas, embeds = [], [], [], []
            time.sleep(0.2)
    if ids:
        col.upsert(ids=ids, documents=texts, metadatas=metas, embeddings=embeds)
        total += len(ids)
        log(f"  final commit {len(ids)} chunks")
    log(f"ChromaDB: ingested {total} new chunks")
    return total

def extract_new_terms(wikitext):
    links = re.findall(r'\[\[([A-Z][a-zA-Z0-9 _]+?)(?:\|[^\]]+)?\]\]', wikitext)
    return list({l.strip() for l in links if l.strip() and l.strip() not in MCID_DICT and len(l.strip()) > 2})

def append_translations(titles):
    new_terms = []
    for title in titles:
        fname = safe_filename(title)
        fpath = os.path.join(PAGES_DIR, fname)
        if os.path.exists(fpath):
            try:
                new_terms.extend(extract_new_terms(open(fpath, encoding='utf-8').read()))
            except:
                pass
    if not new_terms:
        return 0
    mapping = json.load(open(ZH_MAP_FILE, encoding="utf-8")) if os.path.exists(ZH_MAP_FILE) else {}
    added = 0
    for term in set(new_terms):
        if term in mapping:
            continue
        import urllib.parse
        zh = MCID_DICT.get(term)
        if zh:
            mapping[term] = {"zh_title": zh, "zh_url": f"https://zh.minecraft.wiki/w/{urllib.parse.quote(zh, safe='')}", "method": "sync_incremental", "zh_desc": f"[同步更新] {term} = {zh}"}
            added += 1
    with open(ZH_MAP_FILE, "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False, indent=2)
    log(f"Translation: added {added} entries")
    return added

def main():
    log("========== MC Wiki Sync START ==========")
    os.makedirs(PAGES_DIR, exist_ok=True)
    load_mcid()

    # 判断运行模式
    sync_mode = "unknown"
    if not os.path.exists(CHECKPOINT):
        # ===== 第一次：全量同步 =====
        log("Mode: FULL SYNC (no checkpoint)")
        log(f"Total local pages: {len([f for f in os.listdir(PAGES_DIR) if f.endswith('.txt')])}")
        updated_pages, failed_pages = sync_all_pages()
        all_synced = set(f[:-4].replace("_", " ") for f in os.listdir(PAGES_DIR) if f.endswith(".txt"))
        log(f"  Syncing {len(all_synced)} pages to ChromaDB...")
        if CHROMA_AVAILABLE:
            ingest_pages(list(all_synced))
        mark_ingested(list(all_synced))
        append_translations(list(all_synced))
        update_sync_meta(sync_type="full")
        log(f"========== FULL SYNC DONE: {len(updated_pages)} updated, {len(failed_pages)} failed ==========")

    else:
        meta = {}
        if os.path.exists(SYNC_META):
            try:
                meta = json.load(open(SYNC_META))
            except:
                pass
        last_sync = meta.get("last_sync")
        mode = meta.get("mode", "unknown")

        if not last_sync:
            # ===== 有 checkpoint 但无时间记录：往前推1天做增量 =====
            log("Mode: INCREMENTAL (has checkpoint, no last_sync)")
            since = (datetime.utcnow() - timedelta(days=1)).strftime('%Y-%m-%dT%H:%M:%SZ')
            log(f"  Using fallback window: last 24h ({since})")
            changed = get_recent_changes_since(since)
            if not changed:
                log("No changes in last 24h")
                update_sync_meta(sync_type="incremental")
                return 0
            updated_pages, failed_pages = sync_recent(list(changed))
            if updated_pages:
                if CHROMA_AVAILABLE:
                    ingest_pages(updated_pages)
                mark_ingested(updated_pages)
                append_translations(updated_pages)
            update_sync_meta(sync_type="incremental")
            log(f"========== INCREMENTAL DONE: {len(updated_pages)} updated, {len(failed_pages)} failed ==========")
        else:
            # ===== 有时间记录：recentchanges 增量 =====
            log(f"Mode: RECENTCHANGES (last sync: {last_sync})")
            changed = get_recent_changes_since(last_sync)
            if not changed:
                log("No changes since last sync")
                update_sync_meta(sync_type="recentchanges")
                return 0
            updated_pages, failed_pages = sync_recent(list(changed))
            if updated_pages:
                if CHROMA_AVAILABLE:
                    ingest_pages(updated_pages)
                mark_ingested(updated_pages)
                append_translations(updated_pages)
            update_sync_meta(sync_type="recentchanges")
            log(f"========== RECENTCHANGES DONE: {len(updated_pages)} updated, {len(failed_pages)} failed ==========")

    return 0

if __name__ == "__main__":
    sys.exit(main())
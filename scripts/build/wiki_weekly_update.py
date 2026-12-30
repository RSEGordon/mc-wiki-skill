"""
MC Wiki 增量更新 - 增强版（v3 ChromaDB 入库）
新增：下载页面后自动追加到 minecraft_wiki_v3 知识库
"""
import os, sys, time, json, subprocess, urllib.parse, re, hashlib
from datetime import datetime

# ===== Config =====
WIKI_DIR     = "/home/rsegordon/桌面/MinecraftFile/Wiki"
PAGES_DIR    = os.path.join(WIKI_DIR, "pages")
INDEX_FILE   = os.path.join(WIKI_DIR, "wiki_full_content.txt")
LOG_FILE     = os.path.join(WIKI_DIR, "wiki_update.log")
ZH_MAP_FILE  = os.path.join(WIKI_DIR, "wiki_zh_en_mapping.json")
MCID_FILE    = os.path.join(WIKI_DIR, "mcid_lang_EA.json")
CHECKPOINT   = os.path.join(WIKI_DIR, "wiki_ingested_v3.json")
DB_DIR       = "/home/rsegordon/桌面/MinecraftFile/Base/chroma_db"

MCID_DICT    = {}
MAX_PAGES_PER_REQUEST = 500
REQUEST_DELAY = 0.3

# ===== ChromaDB / Embedding =====
CHROMA_COLLECTION = "minecraft_wiki_v3"

try:
    import chromadb
    from sentence_transformers import SentenceTransformer
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False

# ===== Logger =====
def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")

# ===== HTTP =====
def curl_get(url, timeout=60):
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

# ===== MCID =====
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

# ===== Wiki API =====
def get_all_page_titles():
    log("Fetching page list from Minecraft Wiki API...")
    all_titles, apcontinue = [], None
    while True:
        url = f"https://minecraft.wiki/api.php?action=query&list=allpages&aplimit={MAX_PAGES_PER_REQUEST}&format=json"
        if apcontinue:
            url += f"&apcontinue={urllib.parse.quote(apcontinue)}"
        data = curl_get(url)
        if not data:
            break
        try:
            jd = json.loads(data)
            pages = jd.get("query", {}).get("allpages", [])
            if not pages:
                break
            for p in pages:
                all_titles.append(p["title"])
            cont = jd.get("continue", {})
            if not cont:
                break
            apcontinue = cont.get("apcontinue")
            if not apcontinue:
                break
        except:
            break
        time.sleep(REQUEST_DELAY)
    log(f"Got {len(all_titles)} page titles")
    return all_titles

def safe_filename(title):
    s = title.replace("/", "_").replace("\\", "_")
    s = "".join(c if c.isalnum() or c in " _-." else "_" for c in s)
    return s[:200] + ".txt"

REDIRECT_RE = re.compile(r'^#REDIRECT\s*\[\[([^\]]+)\]\]', re.IGNORECASE | re.MULTILINE)

def get_redirect_target(wikitext):
    m = REDIRECT_RE.match(wikitext.strip())
    return m.group(1).strip() if m else None

def check_redirect_stale(title, fname):
    """检查已有 redirect 是否过期。返回 (is_stale, redirect_live_target, target_live_content)"""
    fpath = os.path.join(PAGES_DIR, fname)
    if not os.path.exists(fpath):
        return False, None, None
    try:
        local = open(fpath, encoding="utf-8").read()
    except:
        return False, None, None
    local_target = get_redirect_target(local)
    if not local_target:
        return False, None, None  # 不是 redirect，跳过
    # 抓 live redirect 内容
    url = f"https://minecraft.wiki/api.php?action=parse&page={urllib.parse.quote(title)}&format=json&prop=wikitext"
    data = curl_get(url)
    if not data:
        return False, None, None
    try:
        jd = json.loads(data)
        live = jd.get("parse", {}, {}).get("wikitext", {}).get("*", "")
    except:
        return False, None, None
    live_target = get_redirect_target(live)
    if live_target != local_target:
        # redirect 目标变了，需要重新下载 redirect
        return True, live_target, None
    # redirect 没变，但检查目标页本身是否需要更新
    target_fname = safe_filename(live_target)
    target_fpath = os.path.join(PAGES_DIR, target_fname)
    target_live_url = f"https://minecraft.wiki/api.php?action=parse&page={urllib.parse.quote(live_target)}&format=json&prop=wikitext"
    target_data = curl_get(target_live_url)
    if not target_data:
        return False, None, None
    try:
        target_live_content = json.loads(target_data).get("parse", {}).get("wikitext", {}).get("*", "")
    except:
        return False, None, None
    if os.path.exists(target_fpath):
        try:
            target_local = open(target_fpath, encoding="utf-8").read()
        except:
            target_local = ""
        if target_local.strip() == target_live_content.strip():
            return False, None, None  # 目标页相同，无需更新
    return True, live_target, target_live_content

def download_page(title, filepath):
    url = f"https://minecraft.wiki/api.php?action=parse&page={urllib.parse.quote(title)}&format=json&prop=wikitext"
    data = curl_get(url)
    if not data:
        return False
    try:
        jd = json.loads(data)
        wikitext = jd.get("parse", {}).get("wikitext", {}).get("*", "")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(wikitext)
        return True
    except:
        return False

# ===== Wiki text processing (same as v3 build) =====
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

# ===== Translation =====
def extract_new_terms(wikitext):
    links = re.findall(r'\[\[([A-Z][a-zA-Z0-9 _]+?)(?:\|[^\]]+)?\]\]', wikitext)
    new_terms = []
    for link in links:
        link = link.strip()
        if link and link not in MCID_DICT and len(link) > 2:
            new_terms.append(link)
    return list(set(new_terms))

def append_to_mapping(new_terms):
    added = 0
    mapping = json.load(open(ZH_MAP_FILE, encoding="utf-8")) if os.path.exists(ZH_MAP_FILE) else {}
    for term in new_terms:
        if term in mapping:
            continue
        zh = MCID_DICT.get(term)
        if zh:
            mapping[term] = {
                "zh_title": zh,
                "zh_url": f"https://zh.minecraft.wiki/w/{urllib.parse.quote(zh)}",
                "method": "mcid_incremental",
                "zh_desc": f"[增量更新] {term} = {zh}",
            }
            added += 1
    with open(ZH_MAP_FILE, "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False, indent=2)
    log(f"Translation: added {added} entries")
    return added

# ===== ChromaDB v3 ingestion =====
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

def ingest_to_v3(new_titles, client, model):
    """将新页面入库到 minecraft_wiki_v3"""
    ingested = load_checkpoint()
    to_ingest = [t for t in new_titles if safe_filename(t)[:-4] not in ingested]
    
    if not to_ingest:
        log("ChromaDB v3: nothing new to ingest")
        return

    col = client.get_or_create_collection(CHROMA_COLLECTION)
    # 先看下库里已有多少
    existing_count = col.count()
    log(f"ChromaDB v3: current count={existing_count}, new to ingest={len(to_ingest)}")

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
        cleaned = strip_wiki(raw)
        chunks = chunk_text(cleaned)

        for i, chunk in enumerate(chunks):
            chunk_id = hashlib.md5(f"{fname}:{i}:{page_name}".encode()).hexdigest()[:16]
            ids.append(f"wiki_{chunk_id}")
            texts.append(chunk)
            metas.append({
                "source": "minecraft_wiki",
                "page": page_name,
                "title": title,
                "chunk_idx": i,
                "total_chunks": len(chunks),
            })
            embeds.append(model.encode(chunk).tolist())

        ingested.add(fname[:-4])

        # 每 50 页提交一次
        if len(ids) >= 50:
            col.upsert(ids=ids, documents=texts, metadatas=metas, embeddings=embeds)
            log(f"  committed {len(ids)} chunks (total ingested: {len(ingested)})")
            ids, texts, metas, embeds = [], [], [], []

    # 提交剩余
    if ids:
        col.upsert(ids=ids, documents=texts, metadatas=metas, embeddings=embeds)
        log(f"  committed final {len(ids)} chunks")

    save_checkpoint(ingested)
    new_count = col.count()
    log(f"ChromaDB v3: {existing_count} -> {new_count} (added {new_count - existing_count})")

# ===== Rebuild index =====
def rebuild_index():
    log("Rebuilding full content index...")
    files = sorted([f for f in os.listdir(PAGES_DIR) if f.endswith(".txt")])
    with open(INDEX_FILE, "w", encoding="utf-8") as out:
        out.write(f"# Minecraft Wiki - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        out.write(f"# Total: {len(files)} pages\n\n")
        for fname in files:
            title = fname[:-4].replace("_", " ")
            content = open(os.path.join(PAGES_DIR, fname), encoding="utf-8").read()
            out.write(f"=== {title} ===\n{content}\n\n")
    log(f"Index rebuilt: {INDEX_FILE}")

# ===== Main =====
def main():
    log("========== MC Wiki 增量更新开始 ==========")
    os.makedirs(PAGES_DIR, exist_ok=True)
    load_mcid()

    all_titles = get_all_page_titles()
    if not all_titles:
        log("No titles fetched, aborting")
        return 1

    # 已有页面
    existing = set(f[:-4] for f in os.listdir(PAGES_DIR) if f.endswith(".txt"))
    new_titles = [t for t in all_titles if safe_filename(t)[:-4] not in existing]
    log(f"Existing: {len(existing)}, New to download: {len(new_titles)}")

    if not new_titles:
        log("No new pages, checking existing redirects for staleness...")
        ingested = load_checkpoint()
        stale_redirects = []
        for fname in os.listdir(PAGES_DIR):
            if not fname.endswith(".txt"):
                continue
            title_from_file = fname[:-4].replace("_", " ")
            if title_from_file not in ingested:
                continue
            is_stale, live_target, target_content = check_redirect_stale(title_from_file, fname)
            if is_stale:
                stale_redirects.append((title_from_file, fname, live_target, target_content))
        if not stale_redirects:
            log("No stale redirects, nothing to do")
            return 0
        log(f"Found {len(stale_redirects)} stale redirects, re-downloading...")
        for title, fname, live_target, target_content in stale_redirects:
            fpath = os.path.join(PAGES_DIR, fname)
            download_page(title, fpath)
            if live_target and target_content is not None:
                tfpath = os.path.join(PAGES_DIR, safe_filename(live_target))
                with open(tfpath, "w", encoding="utf-8") as f:
                    f.write(target_content)
                ingested.discard(safe_filename(live_target)[:-4])
            ingested.discard(fname[:-4])
        save_checkpoint(ingested)
        return 0

    # 下载新页面
    success, failed = 0, 0
    new_terms = []

    for i, title in enumerate(new_titles):
        fname = safe_filename(title)
        fpath = os.path.join(PAGES_DIR, fname)
        ok = download_page(title, fpath)
        if ok:
            success += 1
            try:
                content = open(fpath, encoding="utf-8").read()
                new_terms.extend(extract_new_terms(content))
            except:
                pass
        else:
            failed += 1
            log(f"Failed: {title}")
        if (i + 1) % 200 == 0:
            log(f"Progress: {i+1}/{len(new_titles)}, ok={success}, fail={failed}")
        time.sleep(REQUEST_DELAY)

    log(f"Downloaded {success} pages, {failed} failed")

    # 翻译追加
    if new_terms:
        unique = list(set(new_terms))
        added = append_to_mapping(unique)
        log(f"Translation: {added} new entries")

    # ===== ChromaDB v3 入库 =====
    if CHROMA_AVAILABLE:
        try:
            log("Connecting to ChromaDB...")
            client = chromadb.PersistentClient(path=DB_DIR)
            log("Loading embedding model...")
            model = SentenceTransformer('all-MiniLM-L6-v2')
            ingest_to_v3(new_titles, client, model)
        except Exception as e:
            log(f"ChromaDB ingestion error: {e}")
    else:
        log("ChromaDB not available, skipping v3 ingestion")

    # 重建索引
    rebuild_index()
    log(f"========== 更新完成: {success} new pages ==========")
    return 0

if __name__ == "__main__":
    sys.exit(main())

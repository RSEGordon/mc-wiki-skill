#!/usr/bin/env python3
"""
Build MC knowledge base v3: wiki + src_1.21.1 + src_26.2_snapshot_1 + translations.
Each .java file = one chunk, extracting class name, package, method signatures, comments.
New collection: minecraft_wiki_v3
"""
import os, json, re, sys, hashlib
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

# Config
WIKI_DIR       = os.path.expanduser('~/桌面/MinecraftFile/Wiki/pages')
ZH_EN_PATH     = os.path.expanduser('~/桌面/MinecraftFile/wiki_zh_en_mapping.json')
ZH_EN_REV_PATH = os.path.expanduser('~/桌面/MinecraftFile/wiki_zh_en_mapping_reverse.json')
DB_DIR         = os.path.expanduser('~/桌面/MinecraftFile/Base/chroma_db')

SRC_1_21      = os.path.expanduser('~/桌面/MinecraftFile/src_1.21.1/main/java')
SRC_26_2      = os.path.expanduser('~/桌面/MinecraftFile/src_26.2_snapshot_1')

COLLECTION_NAME = "minecraft_wiki_v3"
BATCH_SIZE      = 64
WIKI_BATCH      = 500

print("Loading model...", flush=True)
model = SentenceTransformer('all-MiniLM-L6-v2')
print(f"Model ready (dim={model.get_sentence_embedding_dimension()})", flush=True)

# ─── Wiki helpers ────────────────────────────────────────────────────────────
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

# ─── Java source helpers ──────────────────────────────────────────────────────
def extract_class_info(content: str):
    """Extract package, public class/enum/interface names from a .java file."""
    pkg = ""
    m = re.search(r'^package\s+([\w.]+);', content, re.MULTILINE)
    if m:
        pkg = m.group(1)

    classes = []
    for m in re.finditer(r'(?:public|protected|private)?\s*(?:abstract|final)?\s*(?:class|enum|interface|record|annotation)\s+(\w+)', content):
        classes.append(m.group(1))

    return pkg, classes

def extract_methods(content: str, pkg: str, classes: list):
    """Extract method signatures + comments from Java content."""
    lines = content.split('\n')
    method_entries = []

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Block comment (/** */)
        if stripped.startswith('/**'):
            comment_lines = []
            j = i
            while j < len(lines):
                c = lines[j].strip()
                if c.startswith('/*') and not c.startswith('/**'):
                    break
                # Strip leading * from block comments
                comment_lines.append(re.sub(r'^\s*\*\s?', '', c).strip())
                j += 1
                if j < len(lines) and '*/' in lines[j]:
                    comment_lines.append('*/')
                    j += 1
                    break
            comment_text = ' '.join(l for l in comment_lines if l and l != '*/' and l != '/**').strip()
            if not comment_text:
                comment_text = None
        else:
            comment_text = None

        # Method signature
        m = re.match(r'^\s*((?:public|protected|private|static|final|abstract|synchronized|strictfp)*\s*[\w<>\[\],\s?]+\s+\w+)\s*\((.*?)\)\s*(?:throws[\w,\s]+)?\s*\{?', stripped)
        if m and not stripped.startswith('//') and not stripped.startswith('/*') and not stripped.startswith('*') and stripped:
            ret_type = m.group(1).strip()
            params   = m.group(2).strip()
            sig = f"{ret_type} ({params})"

            for cls in classes:
                entry = f"[{pkg}] {cls}.{sig}"
                if comment_text and len(comment_text) > 3:
                    entry += f" - {comment_text[:200]}"
                method_entries.append(entry)
                break

        i += 1

    return method_entries

def java_file_to_chunks(filepath: str):
    """Convert a .java file into one or more text chunks."""
    try:
        content = Path(filepath).read_text(encoding='utf-8', errors='ignore')
    except:
        return []

    pkg, classes = extract_class_info(content)
    if not classes:
        return []

    methods = extract_methods(content, pkg, classes)

    if methods:
        # One chunk per method
        return methods
    else:
        # Fallback: just the class declaration
        return [f"[{pkg}] {classes[0]}"]

# ─── ChromaDB ────────────────────────────────────────────────────────────────
os.makedirs(DB_DIR, exist_ok=True)
client = chromadb.PersistentClient(path=DB_DIR)
try:
    client.delete_collection(COLLECTION_NAME)
    print("Deleted existing collection", COLLECTION_NAME)
except:
    pass
collection = client.create_collection(name=COLLECTION_NAME,
    metadata={"description": "Minecraft wiki + src_1.21.1 + src_26.2 + zh-en trans"})

def make_id(prefix, term):
    h = hashlib.md5(str(term).encode()).hexdigest()[:12]
    return f"{prefix}_{h}"

# ─── Process wiki files ───────────────────────────────────────────────────────
print("Scanning wiki files...", flush=True)
wiki_files = sorted(Path(WIKI_DIR).glob("*.txt"))
print(f"Found {len(wiki_files)} wiki files", flush=True)

total_embedded = 0
batch_docs, batch_embs, batch_metas, batch_ids = [], [], [], []

for idx, fp in enumerate(wiki_files):
    if idx % 2000 == 0:
        print(f"  [{idx}/{len(wiki_files)}] embedded={total_embedded}", flush=True)

    try:
        raw = fp.read_text(encoding='utf-8', errors='ignore')
        if raw.startswith('#REDIRECT') or len(raw) < 100:
            continue
        clean = strip_wiki(raw)
        if len(clean) < 50:
            continue
        chunks = chunk_text(clean)
        for j, chunk in enumerate(chunks):
            batch_docs.append(chunk)
            batch_metas.append({"source": "wiki", "file": fp.name})
            batch_ids.append(f"w_{fp.name}_{j}")

            if len(batch_docs) >= WIKI_BATCH:
                embs = model.encode(batch_docs, show_progress_bar=False, batch_size=BATCH_SIZE)
                batch_embs = embs.tolist()
                collection.add(embeddings=batch_embs, documents=batch_docs,
                               metadatas=batch_metas, ids=batch_ids)
                total_embedded += len(batch_docs)
                batch_docs, batch_embs, batch_metas, batch_ids = [], [], [], []
    except Exception as e:
        continue

if batch_docs:
    embs = model.encode(batch_docs, show_progress_bar=False, batch_size=BATCH_SIZE)
    batch_embs = embs.tolist()
    collection.add(embeddings=batch_embs, documents=batch_docs,
                   metadatas=batch_metas, ids=batch_ids)
    total_embedded += len(batch_docs)

print(f"Wiki done: {total_embedded} chunks embedded", flush=True)

# ─── Process Java sources ─────────────────────────────────────────────────────
def process_java_dir(java_root: str, source_label: str):
    """Walk a java root and process all .java files."""
    java_files = list(Path(java_root).rglob("*.java"))
    print(f"  [{source_label}] Found {len(java_files)} .java files", flush=True)

    total = 0
    batch_docs, batch_metas, batch_ids = [], [], []

    for fp in java_files:
        rel = fp.relative_to(java_root)
        chunks = java_file_to_chunks(str(fp))
        for chunk in chunks:
            batch_docs.append(chunk)
            batch_metas.append({"source": source_label, "file": str(rel)})
            batch_ids.append(make_id(source_label[:4] + "_f", str(fp) + "|" + chunk[:50]))

            if len(batch_docs) >= WIKI_BATCH:
                embs = model.encode(batch_docs, show_progress_bar=False, batch_size=BATCH_SIZE)
                collection.add(embeddings=embs.tolist(), documents=batch_docs,
                               metadatas=batch_metas, ids=batch_ids)
                total += len(batch_docs)
                batch_docs, batch_metas, batch_ids = [], [], []

    if batch_docs:
        embs = model.encode(batch_docs, show_progress_bar=False, batch_size=BATCH_SIZE)
        collection.add(embeddings=embs.tolist(), documents=batch_docs,
                       metadatas=batch_metas, ids=batch_ids)
        total += len(batch_docs)

    print(f"  [{source_label}] Done: {total} chunks added", flush=True)
    return total

src_1_21_total = process_java_dir(SRC_1_21, "src_1.21")
src_26_2_total = process_java_dir(SRC_26_2, "src_26.2")

# ─── Translation mapping ──────────────────────────────────────────────────────
print("Processing translations...", flush=True)
with open(ZH_EN_PATH) as f:
    zh_en = json.load(f)
with open(ZH_EN_REV_PATH) as f:
    en_zh = json.load(f)

trans_docs, trans_metas, trans_ids = [], [], []

for en_term, info in zh_en.items():
    chunk = f"{en_term} | {info.get('zh_title','')} | {info.get('zh_desc','')}"
    if len(chunk) > 20:
        trans_docs.append(chunk)
        trans_metas.append({"source": "trans", "en": en_term, "zh": info.get('zh_title',''), "type": "zh_en"})
        trans_ids.append(make_id("t_ze", en_term))

for zh_term, info in en_zh.items():
    chunk = f"{zh_term} | {info.get('en_title','')} | {info.get('en_desc','')}"
    if len(chunk) > 20:
        trans_docs.append(chunk)
        trans_metas.append({"source": "trans", "zh": zh_term, "en": info.get('en_title',''), "type": "en_zh"})
        trans_ids.append(make_id("t_ez", zh_term))

print(f"Trans entries: {len(trans_docs)}, embedding...", flush=True)
if trans_docs:
    embs = model.encode(trans_docs, show_progress_bar=False, batch_size=BATCH_SIZE)
    collection.add(embeddings=embs.tolist(), documents=trans_docs,
                   metadatas=trans_metas, ids=trans_ids)

total_count = collection.count()
print(f"\n=== Done! Collection '{COLLECTION_NAME}' has {total_count} items ===", flush=True)
print(f"  wiki:     ~{total_embedded}", flush=True)
print(f"  src_1.21: {src_1_21_total}", flush=True)
print(f"  src_26.2: {src_26_2_total}", flush=True)
print(f"  trans:    {len(trans_docs)}", flush=True)

# ─── Test queries ─────────────────────────────────────────────────────────────
print("\n=== Test Queries ===", flush=True)
for q in ["Sulfur Cube", "嘎枝", "Copper Golem", "Iron Golem", "deepslate", "warden", "sculk"]:
    r = collection.query(query_texts=[q], n_results=5)
    hits = []
    for i, meta in enumerate(r['metadatas'][0]):
        src = meta.get('source', '?')
        name = meta.get('file', meta.get('en', meta.get('zh', '?')))
        hits.append(f"[{src}] {name}")
    print(f"  '{q}' -> {hits}", flush=True)

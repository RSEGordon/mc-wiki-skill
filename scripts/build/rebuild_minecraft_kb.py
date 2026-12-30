#!/usr/bin/env python3
"""
重建 Minecraft Wiki 知识库（中英文语言链）
- 扫描 Wiki/pages/ 所有有效页面
- 提取页面主体内容 + 底部语言链（de/es/fr/ja/ko/zh等）
- 中英文内容都索引，language 标签区分
- 先在 /tmp 建新库，验证成功后再覆盖原库
"""

import re
import os
import json
import hashlib
import chromadb
from pathlib import Path
from datetime import datetime

# ============ 配置 ============
PAGES_DIR = Path("/home/rsegordon/桌面/MinecraftFile/Wiki/pages")
TEMP_KB_DIR = Path("/home/rsegordon/桌面/MinecraftFile/Base/chroma_db_v4_new")
FINAL_KB_DIR = Path("/home/rsegordon/桌面/MinecraftFile/Base/chroma_db")
COLLECTION_NAME = "minecraft_wiki_v3"
CHUNK_SIZE = 600  # 每块字符数
EMBED_BATCH = 100  # embedding 批量大小

# 支持的语言（排除 en 本身，因为页面默认就是英文）
LANG_CODES = ['de', 'es', 'fr', 'it', 'ja', 'ko', 'lzh', 'pl', 'pt', 'ru', 'uk', 'zh', 'zh-tw', 'zh-cn']

# 中文译名映射。2026-11-04 起统一读 build_mc_glossary.py 的合并产物：
#   terms      英文名 → 简体中文（官方游戏语言文件，随版本更新）
#   wiki_index 中文名 → 英文页名（查页面用，这里不用）
# 旧的 wiki_zh_en_mapping.json 只作为没有新文件时的兜底。
ZH_MAP = {}

def load_zh_map():
    global ZH_MAP
    root = Path("/home/rsegordon/桌面/MinecraftFile")
    merged = root / "mc_glossary_official.json"
    if merged.is_file():
        try:
            blob = json.load(open(merged, encoding="utf-8"))
            ZH_MAP = {en: {"zh_title": zh} for en, zh in (blob.get("terms") or {}).items()}
            print(f"  中文映射 loaded: {len(ZH_MAP)} entries from {merged.name}（官方语言文件）")
            return
        except Exception as e:
            print(f"  ⚠️ 读 {merged.name} 失败: {e}，退回旧表")
    for p in [root / "wiki_zh_en_mapping.json"]:
        if p.exists():
            try:
                ZH_MAP = json.load(open(p, encoding="utf-8"))
                print(f"  中文映射 loaded: {len(ZH_MAP)} entries from {p.name}（旧表兜底）")
                return
            except Exception:
                pass

def get_zh_title(en_title: str, lang_links: dict) -> str:
    """获取中文译名：优先用 Wiki lang_links 的 zh，其次用术语表"""
    if 'zh' in lang_links:
        return lang_links['zh']
    if 'zh-cn' in lang_links:
        return lang_links['zh-cn']
    v = ZH_MAP.get(en_title)
    if isinstance(v, dict):
        return v.get("zh_title", "")
    return v if isinstance(v, str) else ""

# ============ 工具函数 ============

def normalize_title(filename: str) -> str:
    """文件名 → 页面标题"""
    name = filename.rsplit('.', 1)[0] if '.' in filename else filename
    # 还原空格和下划线
    return name.replace('_', ' ')

def extract_lang_links(content: str) -> dict:
    """从页面底部提取语言链链接"""
    langs = {}
    # 匹配 [[xx:内容]] 格式
    pattern = r'\[\[([a-z]{2}(?:-[a-z]{2})?):([^\]]+)\]\]'
    for m in re.finditer(pattern, content):
        lang_code = m.group(1).lower()
        lang_title = m.group(2).strip()
        if lang_code in LANG_CODES:
            langs[lang_code] = lang_title
    return langs

def clean_content(content: str) -> str:
    """清理 wiki 标记，保留可读文本"""
    # 移除 template 标签
    content = re.sub(r'\{\{[^}]+\}\}', '', content)
    # 移除 #REDIRECT
    content = re.sub(r'^#REDIRECT.*', '', content, flags=re.MULTILINE)
    content = re.sub(r'^#Redirect.*', '', content, flags=re.MULTILINE)
    # 移除 wiki 链接，保留文字
    content = re.sub(r'\[\[([^\]|]+)\|([^\]]+)\]\]', r'\2', content)
    content = re.sub(r'\[\[([^\]|]+)\]\]', r'\1', content)
    content = re.sub(r'\[\[[^\]]+\|', '', content)
    # 移除 HTML 标签
    content = re.sub(r'<[^>]+>', '', content)
    # 移除文件引用
    content = re.sub(r'^File:.*', '', content, flags=re.MULTILINE)
    content = re.sub(r'\[\[File:[^\]]+\]\]', '', content)
    # 移除引用
    content = re.sub(r'<ref[^>]*>.*?</ref>', '', content, flags=re.DOTALL)
    content = re.sub(r'<ref[^>]*/>', '', content)
    # 移除标题标记但保留文字
    content = re.sub(r'^={2,6}\s*', '', content)
    content = re.sub(r'\s*={2,6}$', '', content, flags=re.MULTILINE)
    # 移除多余空行
    content = re.sub(r'\n{3,}', '\n\n', content)
    return content.strip()

def chunk_text(text: str, chunk_size: int = CHUNK_SIZE) -> list:
    """按段落分块"""
    # 先按双换行分段
    paragraphs = re.split(r'\n\s*\n', text)
    chunks = []
    current = ""
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        if len(current) + len(para) < chunk_size:
            current += "\n" + para
        else:
            if current.strip():
                chunks.append(current.strip())
            # 如果单段落超长，按句子再分
            while len(para) > chunk_size:
                chunks.append(para[:chunk_size])
                para = para[chunk_size:]
            current = para
    if current.strip():
        chunks.append(current.strip())
    return [c for c in chunks if len(c) > 50]  # 过滤太短的块

def generate_id(page: str, lang: str, chunk_idx: int) -> str:
    return hashlib.md5(f"{page}|{lang}|{chunk_idx}".encode()).hexdigest()[:16]

# ============ 主逻辑 ============

def build_kb(kb_path: Path, overwrite: bool = True):
    """构建知识库"""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 开始重建知识库...")
    print(f"KB 路径: {kb_path}")
    
    # 创建 ChromaDB client
    kb_path.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(kb_path))
    
    if overwrite:
        try:
            client.delete_collection(COLLECTION_NAME)
            print(f"  已删除旧 collection: {COLLECTION_NAME}")
        except:
            pass
    
    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"description": "Minecraft Wiki v3 with multilingual links"}
    )
    print(f"  创建新 collection: {COLLECTION_NAME}")
    
    # 获取所有页面
    all_pages = [f for f in os.listdir(PAGES_DIR) if f.endswith('.txt')]
    total_pages = len(all_pages)
    print(f"  总页面数: {total_pages}")

    # 加载中文映射
    load_zh_map()

    # 统计
    processed = 0
    skipped_redirect = 0
    total_chunks = 0
    lang_stats = {l: 0 for l in LANG_CODES}
    lang_stats['en'] = 0
    
    ids_list = []
    emb_list = []
    doc_list = []
    meta_list = []
    
    for idx, fname in enumerate(all_pages):
        if idx % 2000 == 0:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] 进度: {idx}/{total_pages} ({100*idx/total_pages:.1f}%)")
        
        fpath = PAGES_DIR / fname
        try:
            content = fpath.read_text(encoding='utf-8', errors='ignore')
        except:
            continue
        
        title = normalize_title(fname)
        
        # 跳过 redirect
        if re.match(r'^#REDIRECT', content.strip()):
            skipped_redirect += 1
            continue
        
        # 提语言链
        lang_links = extract_lang_links(content)

        # 获取中文译名，注入到 chunk 里
        # 优先用 lang_links 中的英文标题查 mapping（如 Crepitante 页面里的 [[en:Creaking]]）
        # 其次用 page 文件名查到 mapping（文件名是英文的情况下）
        zh_lookup_key = lang_links.get('en') or title
        zh_title = get_zh_title(zh_lookup_key, lang_links)

        # 清理内容（去掉底部的语言链）
        main_content = clean_content(content)

        # 分块
        chunks = chunk_text(main_content)

        # 添加英文 chunks（纯正文，不注入 zh_title，避免干扰 embedding）
        en_title = title
        for ci, chunk in enumerate(chunks):
            chunk_id = generate_id(en_title, 'en', ci)
            ids_list.append(chunk_id)
            doc_list.append(chunk)  # 纯英文内容
            meta_list.append({
                "page": en_title,
                "title": en_title,
                "zh_title": zh_title,
                "lang": "en",
                "chunk_idx": ci,
                "total_chunks": len(chunks),
                "source": "minecraft_wiki",
                "translations": json.dumps(lang_links, ensure_ascii=False)
            })
            lang_stats['en'] += 1
            
            # 批量添加
            if len(ids_list) >= EMBED_BATCH:
                collection.add(ids=ids_list, documents=doc_list, metadatas=meta_list)
                total_chunks += len(ids_list)
                ids_list, emb_list, doc_list, meta_list = [], [], [], []
        
        # 添加各语言翻译 chunks
        for lang_code, lang_title in lang_links.items():
            # 翻译 title 作为 chunk，注入中英文标题方便双向检索
            chunk_id = generate_id(en_title, lang_code, 0)
            ids_list.append(chunk_id)
            doc_list.append(f"{en_title} {lang_title}")  # 中英双语
            meta_list.append({
                "page": en_title,
                "title": lang_title,
                "en_title": en_title,
                "lang": lang_code,
                "chunk_idx": 0,
                "total_chunks": 1,
                "source": "minecraft_wiki",
                "translations": ""
            })
            lang_stats[lang_code] += 1
            
            if len(ids_list) >= EMBED_BATCH:
                collection.add(ids=ids_list, documents=doc_list, metadatas=meta_list)
                total_chunks += len(ids_list)
                ids_list, emb_list, doc_list, meta_list = [], [], [], []
        
        processed += 1
    
    # 剩余的
    if ids_list:
        collection.add(ids=ids_list, documents=doc_list, metadatas=meta_list)
        total_chunks += len(ids_list)
    
    final_count = collection.count()
    
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 完成!")
    print(f"  处理页面: {processed}")
    print(f"  跳过 redirect: {skipped_redirect}")
    print(f"  总 chunks: {final_count}")
    print(f"  语言分布:")
    for lang, cnt in sorted(lang_stats.items(), key=lambda x: -x[1]):
        if cnt > 0:
            print(f"    {lang}: {cnt}")
    
    return final_count

def main():
    import sys
    
    # 先在 /tmp 建新库
    print("=" * 50)
    print("Minecraft Wiki 知识库重建")
    print("=" * 50)
    
    count = build_kb(TEMP_KB_DIR, overwrite=True)
    
    if count > 1000:
        print(f"\n✅ 新库验证成功 ({count} chunks)")
        print(f"  路径: {TEMP_KB_DIR}")
        print(f"\n是否覆盖原库? (Ctrl+C 取消，自动覆盖)")
        import time
        for i in range(5):
            print(f"  {5-i} 秒后自动覆盖原库...")
            time.sleep(1)
        
        # 覆盖原库
        import shutil
        # 先删原库（重命名做备份）
        backup_dir = FINAL_KB_DIR.parent / f"chroma_db_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        shutil.move(FINAL_KB_DIR, backup_dir)
        print(f"  原库备份到: {backup_dir}")
        
        # 移动新库
        shutil.move(TEMP_KB_DIR, FINAL_KB_DIR)
        print(f"  新库已移到: {FINAL_KB_DIR}")
        print("\n✅ 知识库重建完成!")
    else:
        print(f"\n❌ 新库 chunk 数异常 ({count})，不覆盖原库")
        sys.exit(1)

if __name__ == '__main__':
    main()

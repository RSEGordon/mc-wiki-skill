#!/usr/bin/env python3
"""在 mcdelta 的版本差异里检索。

问「X 是哪个版本变的」「Y 以前怎么算的」「Z 为什么改」这类，先在这里找：
它记的是机制层面的前后对比，还带「什么场景下能看出差异」，比 Wiki 的
HistoryLine 细，比官方 changelog 的技术含量高。

用法
----
    python3 ~/.hermes/bin/mcdelta_search.py 地狱门 加载票
    python3 ~/.hermes/bin/mcdelta_search.py 活塞 推动上限 --n 5
    python3 ~/.hermes/bin/mcdelta_search.py 传送门 --category block_item
    python3 ~/.hermes/bin/mcdelta_search.py --tag PortalForcer
    python3 ~/.hermes/bin/mcdelta_search.py --version 19w36a
    python3 ~/.hermes/bin/mcdelta_search.py 刷怪 --full     # 打全文

打分方式：命中的词按稀缺度加权（idf），标题命中再加权 —— 标题里出现的词
通常就是这条差异的主题，比正文里带一句更有说明力。
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path.home() / "桌面" / "MinecraftFile" / "MC" / "mcdelta"
_EN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{1,}")
_CN_RE = re.compile(r"[\u4e00-\u9fff]+")

_STOP = {
    "的", "了", "是", "在", "和", "与", "或", "也", "都", "就", "而", "被", "把", "对",
    "这", "那", "一个", "可以", "会", "有", "不", "没", "中", "上", "下", "后", "前",
    "版本", "变化", "差异", "场景", "出现", "现在", "之前", "之后", "时", "为", "从",
    "到", "以及", "如果", "因为", "所以", "但是", "还有", "已经", "没有", "这个", "那个",
}


def load_alias():
    """俗称 → 标准词。群里说「地狱门」，数据里写的是「下界传送门」。"""
    ap = ROOT / "alias_map.json"
    if not ap.is_file():
        return {}
    try:
        raw = json.loads(ap.read_text(encoding="utf-8"))
    except ValueError:
        return {}
    return {k: v for k, v in raw.items()
            if not k.startswith("_") and isinstance(v, list)}


def expand_aliases(words, alias):
    """把俗称展开成标准词，也把标准词反向展开回俗称，两头都能对上。"""
    out = list(words)
    for w in words:
        for std in alias.get(w, []):
            if std not in out:
                out.append(std)
        # 反过来：用户搜「下界传送门」，也带上俗称的说法
        for k, v in alias.items():
            if w in v and k not in out:
                out.append(k)
    return out


def load():
    """只拿检索真正要用的东西。

    原来这里把 105 MB 的 index.json 和 10 MB 的 jsonl 全读进来，
    一次查询 5.2 秒 —— 群里等五秒等于不能用。现在词表走 SQLite、
    正文按需取行，查询降到零点几秒。
    """
    jl = ROOT / "mcdelta.jsonl"
    db = ROOT / "index.sqlite"
    vs = ROOT / "versions.json"
    if not jl.is_file() or not db.is_file():
        raise SystemExit(
            f"找不到 {jl} 或 {db}\n先跑一次 ~/.hermes/bin/build_mcdelta_index.py")
    versions = json.loads(vs.read_text(encoding="utf-8")) if vs.is_file() else []
    return jl, db, versions


def fetch_rows(jl, wanted):
    """按行号取指定条目。wanted 是行号集合，一次扫完，不整体载入。"""
    wanted = set(wanted)
    if not wanted:
        return {}
    out = {}
    with jl.open(encoding="utf-8") as fh:
        for i, line in enumerate(fh):
            if i in wanted and line.strip():
                out[i] = json.loads(line)
    return out


def count_rows(jl):
    n = 0
    with jl.open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                n += 1
    return n


def lookup_posting(db, terms):
    """词 → 条目行号列表。走 SQLite 主键，一次取完。"""
    import sqlite3
    from array import array
    if not terms:
        return {}
    conn = sqlite3.connect(db)
    try:
        marks = ",".join("?" * len(terms))
        rows = conn.execute(
            f"SELECT term, ids FROM postings WHERE term IN ({marks})", list(terms)
        ).fetchall()
    finally:
        conn.close()
    res = {}
    for term, blob in rows:
        arr = array("I")
        arr.frombytes(blob)
        res[term] = list(arr)
    return res


def tokens(text: str):
    """跟建索引时用同一套切法：jieba 词 + 2-4 字 n-gram。

    两边必须一致，否则建索引时塞进去的「加载票」，查询时又被切成
    「加载 + 票」，照样对不上。
    """
    out = []
    for m in _EN_RE.finditer(text):
        out.append(m.group(0).lower())
    for m in _CN_RE.finditer(text):
        chunk = m.group(0)
        if len(chunk) <= 1:
            continue
        try:
            import jieba
            words = jieba.lcut(chunk)
        except Exception:                   # noqa: BLE001
            words = [chunk[i:i + 2] for i in range(len(chunk) - 1)]
        for w in words:
            w = w.strip()
            if len(w) >= 2 and w not in _STOP:
                out.append(w)
        # 上限放到 6：只做 2-4 字的话，「下界传送门」「末地传送门」这种
        # 五字专有名词一个都切不到 —— 实测搜它们零命中，「加载票」三字才
        # 侥幸命中。中文 MC 名词普遍 3-5 字，6 字封顶够用。
        for n in range(2, min(6, len(chunk)) + 1):
            for i in range(len(chunk) - n + 1):
                gram = chunk[i:i + n]
                if gram not in _STOP:
                    out.append(gram)
    return out


def search(posting, total, query, rows, n=8, category=None, tag=None, version=None):
    """posting = 词→行号；rows = 行号→条目内容（只有需要的那些）。"""
    qs = tokens(query)
    if not qs:
        return []
    qs = expand_aliases(qs, load_alias())
    total = max(1, total)
    scores = {}
    for q in qs:
        ids = posting.get(q) or []
        if not ids:
            continue
        # 词越罕见越值钱（idf）；同时压一下超高频词的贡献，
        # 不然「版本」「方块」这种满世界都有的词会把排序带歪。
        idf = math.log(1 + total / (1 + len(ids)))
        if len(ids) > total * 0.3:
            idf *= 0.3
        for i in ids:
            scores[i] = scores.get(i, 0.0) + idf
    if not scores:
        return []
    hits = []
    for i, sc in scores.items():
        row = rows.get(i)
        if row is None:
            continue
        if category and row.get("category") != category:
            continue
        if version and version not in (row.get("version") or ""):
            continue
        if tag:
            low = tag.lower()
            if not any(low in str(t).lower() for t in row.get("tags") or []):
                continue
        # 标题命中的加权：标题就是这条差异的主题
        title_low = (row.get("title") or "").lower()
        boost = sum(1.5 for q in qs if q in title_low)
        hits.append((sc + boost, row))
    hits.sort(key=lambda x: -x[0])
    return hits[:n]


def render(row, score=None, full=False):
    head = f"[{row.get('version') or '?'}] {row.get('title') or '?'}"
    if score is not None:
        head = f"(相关度 {score:.1f}) " + head
    out = [head]
    if row.get("category") or row.get("tags"):
        bits = []
        if row.get("category"):
            bits.append(f"类别 {row['category']}")
        if row.get("tags"):
            bits.append("标签 " + "、".join(str(t) for t in row["tags"][:6]))
        out.append("    " + " | ".join(bits))
    for sec in row.get("sections") or []:
        body = sec.get("text") or ""
        if not full and len(body) > 400:
            body = body[:400] + "…"
        heading = sec.get("heading") or ""
        out.append(f"  {('## ' + heading) if heading else '   '} {body}".rstrip())
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("query", nargs="*", help="检索词，空格分隔")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--category", help="entity / block_item / ui / worldgen / command / network / world_run / admin / protocol")
    ap.add_argument("--tag", help="按类名筛，例如 PortalForcer")
    ap.add_argument("--version", help="按版本筛，例如 19w36a")
    ap.add_argument("--full", action="store_true", help="打全文不截断")
    args = ap.parse_args()

    jl, db, versions = load()

    if not args.query and not (args.tag or args.version or args.category):
        total = count_rows(jl)
        print(f"共 {total} 条差异，{len(versions)} 个版本")
        if versions:
            print(f"版本范围：{versions[0]['name']} → {versions[-1]['name']}")
        print("\n用法示例：")
        print("  mcdelta_search.py 地狱门 加载票")
        print("  mcdelta_search.py 活塞 --category block_item")
        print("  mcdelta_search.py --tag PortalForcer")
        print("  mcdelta_search.py --version 19w36a")
        return 0

    if not args.query:
        # 只按 tag / version / category 筛：得扫全表，但只在有筛条件时走这条路
        picked = []
        with jl.open(encoding="utf-8") as fh:
            for i, line in enumerate(fh):
                if not line.strip():
                    continue
                row = json.loads(line)
                if args.category and row.get("category") != args.category:
                    continue
                if args.version and args.version not in (row.get("version") or ""):
                    continue
                if args.tag and not any(args.tag.lower() in str(t).lower()
                                        for t in row.get("tags") or []):
                    continue
                picked.append(row)
                if len(picked) >= args.n:
                    break
        print(f"命中 {len(picked)} 条：\n")
        for r in picked:
            print(render(r, full=args.full))
            print()
        return 0

    total = count_rows(jl)
    posting = lookup_posting(db, expand_aliases(tokens(" ".join(args.query)), load_alias()))
    if not posting:
        print("没找到相关差异。换个说法试试，或者去掉 --category / --tag 限制再看看。")
        return 0

    # 先按行号粗排（不载正文），取前 n*6 再取内容精排 —— 避免把两万条全读进来
    rough = {}
    for q, ids in posting.items():
        idf = math.log(1 + max(1, total) / (1 + len(ids)))
        if len(ids) > total * 0.3:
            idf *= 0.3
        for i in ids:
            rough[i] = rough.get(i, 0.0) + idf
    top_ids = [i for i, _ in sorted(rough.items(), key=lambda x: -x[1])[: args.n * 6]]
    rows = fetch_rows(jl, top_ids)

    hits = search(posting, total, " ".join(args.query), rows, n=args.n,
                  category=args.category, tag=args.tag, version=args.version)
    if not hits:
        print("没找到相关差异。换个说法试试，或者去掉 --category / --tag 限制再看看。")
        return 0
    print(f"命中 {len(hits)} 条：\n")
    for sc, row in hits:
        print(render(row, score=sc, full=args.full))
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

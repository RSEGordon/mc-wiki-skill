#!/usr/bin/env python3
"""把 mcdelta 的版本差异数据整理成本地可检索的形态。

数据来源
--------
https://mcdeltasearch.hotpad100c.workers.dev/  →  上游 GitHub 仓库 Fallen-Breath/mcdelta
协议 WTFPL。装置名称参考 TechMC Glossary（MIT）。

它跟本地 Wiki 的关系是互补的：Wiki 记「现在是什么样」，官方 changelog 记
「这版新增了什么」，而 mcdelta 记的是**机制层面的前后对比** —— 同一个机制在
上一个版本怎么算、这一版怎么算、什么场景下能看出差别。群里问「X 是哪个版本
变的」「Y 以前是怎么算的」，前两个源给不了这个粒度。

产出（都放在 MC/mcdelta/ 下）
-----------------------------
versions.json   449 个版本的表，含大版本、版本名、显示名、差异条数
mcdelta.jsonl   9739 条差异，一条一行，方便 grep 和程序读
index.json      倒排索引：词 → 条目编号列表
concepts.json   60 个机制名 + 339 个概念，带中英文别名和对应类名

用法
----
    /home/rsegordon/.hermes/hermes-agent/venv/bin/python3 \
        ~/.hermes/bin/build_mcdelta_index.py [--raw DIR] [--out DIR]

只读 raw/docs.json，其余全部重新生成。mcdelta 上游更新时重跑一次即可。
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

DEFAULT_ROOT = Path.home() / "桌面" / "MinecraftFile" / "MC" / "mcdelta"

# 分词只用来建索引，不参与展示。英文类名保持原样，中文走 jieba。
_EN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{1,}")
_CN_RE = re.compile(r"[\u4e00-\u9fff]+")

# 这些词在每条里都出现，进了索引等于没进
_STOP = {
    "的", "了", "是", "在", "和", "与", "或", "也", "都", "就", "而", "被", "把", "对",
    "这", "那", "一个", "可以", "会", "有", "不", "没", "中", "上", "下", "后", "前",
    "版本", "变化", "差异", "场景", "出现", "现在", "之前", "之后", "时", "为", "从",
    "到", "以及", "如果", "因为", "所以", "但是", "还有", "已经", "没有", "这个", "那个",
}


def tokenize(text: str):
    """jieba 词 + 原文 2-4 字 n-gram，两套都进。

    只靠 jieba 不行：它不知道「下界传送门」「加载票」是一个词，会切成
    「下界 + 传送门」「加载 + 票」，单字还被过滤掉 —— 结果专有名词一个都
    搜不到，只剩碎词。实测「加载票」零命中、「下界传送门」零命中，
    就是这么来的。

    补 n-gram 之后，原文里出现的连续几个字一定能被搜到，代价是索引变大
    （两万多个词涨到二十多万），但检索是本地内存操作，几十毫秒的事。
    """
    out = []
    for m in _EN_RE.finditer(text):
        out.append(m.group(0).lower())
    for m in _CN_RE.finditer(text):
        chunk = m.group(0)
        if len(chunk) <= 1:
            continue
        for w in _jieba_cut(chunk):
            w = w.strip()
            if len(w) >= 2 and w not in _STOP:
                out.append(w)
        # 2-4 字滑窗：专有名词靠这个兜住
        # 上限放到 6：只做 2-4 字的话，「下界传送门」「末地传送门」这种
        # 五字专有名词一个都切不到 —— 实测搜它们零命中，「加载票」三字才
        # 侥幸命中。中文 MC 名词普遍 3-5 字，6 字封顶够用。
        for n in range(2, min(6, len(chunk)) + 1):
            for i in range(len(chunk) - n + 1):
                gram = chunk[i:i + n]
                if gram not in _STOP:
                    out.append(gram)
    return out


def _jieba_cut(s):
    try:
        import jieba
        return jieba.lcut(s)
    except Exception:                      # noqa: BLE001
        # 没装 jieba 就退成 2-gram，召回差一点但不会崩
        return [s[i:i + 2] for i in range(len(s) - 1)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=str(DEFAULT_ROOT / "raw"))
    ap.add_argument("--out", default=str(DEFAULT_ROOT))
    ap.add_argument("--with-json", action="store_true",
                    help="额外生成 index.json（人工查看用，搜索不需要）")
    args = ap.parse_args()

    raw, out = Path(args.raw), Path(args.out)
    docs_path = raw / "docs.json"
    if not docs_path.is_file():
        print(f"✗ 找不到 {docs_path}，先把 docs.json 下下来")
        return 1

    data = json.loads(docs_path.read_text(encoding="utf-8"))
    versions_raw, docs = data["versions"], data["docs"]
    print(f"读到 {len(docs)} 条差异，{len(versions_raw)} 个版本")

    # 版本表：上游是 [大版本, 版本名, 版本名, 显示名, 条数]，只留有用的
    versions = []
    for v in versions_raw:
        major, name, _dup, label = (list(v) + ["", ""])[:4]
        count = v[4] if len(v) > 4 else 0
        versions.append({
            "major": major, "name": name, "label": label, "count": count,
        })
    (out / "versions.json").write_text(
        json.dumps(versions, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✓ versions.json  {len(versions)} 个版本")

    # 差异条目：拍平成一条一行
    rows = []
    for r in docs:
        vi, title, _t2, sections, tags, form, order, category = (list(r) + [None] * 8)[:8]
        ver = versions[vi] if 0 <= vi < len(versions) else {}
        secs = []
        for sec in (sections or []):
            if isinstance(sec, (list, tuple)) and len(sec) >= 2:
                secs.append({"heading": sec[0] or "", "text": sec[1] or ""})
        rows.append({
            "idx": len(rows),
            "version": ver.get("name", ""),
            "version_label": ver.get("label", ""),
            "major": ver.get("major", ""),
            "title": title,
            "sections": secs,
            "tags": tags or [],
            "form": form,
            "order": order,
            "category": category,
        })
    with (out / "mcdelta.jsonl").open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"✓ mcdelta.jsonl  {len(rows)} 条")

    # 倒排索引：词 → 出现过的条目编号
    index = defaultdict(list)
    for row in rows:
        blob = " ".join(
            [row["title"], *row["tags"], *[s["text"] for s in row["sections"]]]
        )
        for tok in set(tokenize(blob)):
            index[tok].append(row["idx"])
    # 词表默认只出 SQLite。JSON 版留着做人工查看/grep，但搜索不走它 ——
    # 它 105 MB，每次读进来解析要五秒，纯属白占。
    if args.with_json:
        (out / "index.json").write_text(
            json.dumps({k: v for k, v in index.items()}, ensure_ascii=False),
            encoding="utf-8")
        print(f"✓ index.json  {len(index):,} 个词（--with-json）")
    else:
        print(f"· 跳过 index.json（{len(index):,} 个词，要的话加 --with-json）")

    # SQLite 版：查询走这个。
    # 原来是每次查询把 105 MB 的 index.json 读进来再 json.loads，实测 5.2 秒 ——
    # 群里答一句话等五秒，等于不能用。SQLite 带索引查，只取命中的那几十行。
    # 条目 id 用二进制存（array('I')），比存 JSON 数组省一半以上空间。
    import sqlite3
    from array import array

    db_path = out / "index.sqlite"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("CREATE TABLE postings (term TEXT PRIMARY KEY, ids BLOB)")
    conn.executemany(
        "INSERT INTO postings (term, ids) VALUES (?, ?)",
        ((term, array("I", ids).tobytes()) for term, ids in index.items()),
    )
    conn.commit()
    conn.close()
    print(f"✓ index.sqlite  {db_path.stat().st_size / 1048576:.1f} MB")

    # 概念词典原样搬过来，读取方不用再去 raw 里翻
    concepts_src = raw / "concepts.json"
    if concepts_src.is_file():
        (out / "concepts.json").write_text(
            concepts_src.read_text(encoding="utf-8"), encoding="utf-8")
        c = json.loads(concepts_src.read_text(encoding="utf-8"))
        print(f"✓ concepts.json  {len(c.get('mechanisms', {}))} 个机制 / "
              f"{len(c.get('concepts', []))} 个概念")

    print(f"\n全部落在 {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""扫本地 MC Wiki 副本，生成 Java 版更新日志索引。

本地 Wiki 里同一个快照页常有四五种写法（`26.4 Snapshot 4` / `26.4 snapshot 4`
/ `26.4-snapshot-4` / `26.4-snap1`），其中只有一个是真的正文，其余是 #REDIRECT。
这个脚本把它们归并成一个规范版本号，留最大的那个文件当正文。

产物（都在 Wiki/ 下）：
  changelog_index.json  机器读，含每个版本的正文文件名 + 别名 + 字节数
  changelog_index.md    人读，按版本从新到旧

用法：python3 mc_changelog_index.py [--quiet]
有新快照入库后重跑一次即可，或者挂 cron 每天跑。
"""

import argparse
import json
import pathlib
import re
import sys
from datetime import datetime

WIKI_ROOT = pathlib.Path.home() / "桌面/MinecraftFile/Wiki"
PAGES = WIKI_ROOT / "pages"
OUT_JSON = WIKI_ROOT / "changelog_index.json"
OUT_MD = WIKI_ROOT / "changelog_index.md"

# 版本历史汇总页不是更新日志，排除
EXCLUDE = ("Development versions", "Version history", "version history", "edition")


def parse(name):
    """从文件名解析版本，规范化成统一写法。解析不出返回 None。"""
    stem = name[:-4] if name.lower().endswith(".txt") else name
    m = re.fullmatch(r"Java Edition (.+)", stem)
    if not m:
        return None
    raw = m.group(1).strip()
    if any(x in raw for x in EXCLUDE):
        return None

    # 正式版: 1.21.5 / 26.4
    mm = re.fullmatch(r"(\d+\.\d+(?:\.\d+)?)", raw)
    if mm:
        return (tuple(int(x) for x in mm.group(1).split(".")), 9, 0, mm.group(1))

    # 快照: 26.4 Snapshot 5 / 26.4 snapshot 5 / 26.4-snapshot-5 / 26.4-snap1
    mm = re.fullmatch(r"(\d+\.\d+)[\s\-_]*(?:[Ss]napshot|snap)[\s\-_]*(\d+)", raw)
    if mm:
        base = tuple(int(x) for x in mm.group(1).split("."))
        n = int(mm.group(2))
        return (base, 5, n, f"{mm.group(1)} Snapshot {n}")

    # pre-release: 26.3-pre1 / 26.3 Pre-Release 1
    mm = re.fullmatch(
        r"(\d+\.\d+)[\s\-_]*(?:[Pp]re[\s\-_]*[Rr]elease|[Pp]re)[\s\-_]*(\d+)", raw
    )
    if mm:
        base = tuple(int(x) for x in mm.group(1).split("."))
        n = int(mm.group(2))
        return (base, 3, n, f"{mm.group(1)} pre-release {n}")

    # rc: 26.3-rc-1 / 26.3 Release Candidate 1
    mm = re.fullmatch(
        r"(\d+\.\d+)[\s\-_]*(?:rc|Release Candidate)[\s\-_]*(\d+)", raw, re.I
    )
    if mm:
        base = tuple(int(x) for x in mm.group(1).split("."))
        n = int(mm.group(2))
        return (base, 4, n, f"{mm.group(1)} rc {n}")

    return None


def build():
    if not PAGES.is_dir():
        sys.exit(f"找不到 Wiki 页面目录: {PAGES}")

    groups = {}
    for f in PAGES.glob("*.txt"):
        key = parse(f.name)
        if not key:
            continue
        size = f.stat().st_size
        if size <= 0:  # 空页（通常是还没写的版本），没用
            continue
        order, kind, num, canonical = key
        g = groups.setdefault(
            canonical, {"key": (order, kind, num), "files": []}
        )
        g["files"].append((f.name, size))

    entries = []
    for canonical, g in groups.items():
        files = sorted(g["files"], key=lambda x: -x[1])
        main = files[0]
        entries.append({
            "version": canonical,
            "file": main[0],
            "size": main[1],
            "aliases": [n for n, _ in files[1:]],
            "_sort": g["key"],
        })

    entries.sort(key=lambda e: e["_sort"], reverse=True)
    for e in entries:
        del e["_sort"]
    return entries


def write(entries):
    OUT_JSON.write_text(
        json.dumps(
            {
                "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "root": str(PAGES),
                "count": len(entries),
                "entries": entries,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )

    lines = [
        "# Minecraft Java 版更新日志索引",
        "",
        f"> 自动生成于 {datetime.now().strftime('%Y-%m-%d %H:%M')}，"
        f"共 {len(entries)} 个版本页。",
        f"> 全部在 `{PAGES}/` 下，按版本从新到旧排。",
        "> 格式 `版本 → 文件名（字节数）`，文件名是正文那个；别名是同一页的其它写法，多半只有一行 #REDIRECT。",
        "",
    ]
    current_major = None
    for e in entries:
        major = e["version"].split(" ")[0].split("-")[0]
        if major != current_major:
            current_major = major
            lines.append(f"\n## {major}")
        alias = f" · 别名: {', '.join(e['aliases'])}" if e["aliases"] else ""
        lines.append(f"- **{e['version']}** → `{e['file']}` ({e['size']:,} 字节){alias}")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true", help="不打印统计")
    args = ap.parse_args()
    entries = build()
    write(entries)
    if not args.quiet:
        print(f"索引已更新：{len(entries)} 个版本")
        print(f"  {OUT_JSON}")
        print(f"  {OUT_MD}")
        print()
        print("最新 10 个：")
        for e in entries[:10]:
            alias = f" (别名 {len(e['aliases'])})" if e["aliases"] else ""
            print(f"  {e['version']:24s} {e['size']:>8,} B  {e['file']}{alias}")


if __name__ == "__main__":
    main()

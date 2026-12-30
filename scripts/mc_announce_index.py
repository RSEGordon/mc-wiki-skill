#!/usr/bin/env python3
"""扫 MC 版本更新公告的产物目录，生成一份「哪个版本有哪些文件」的索引。

产物由 `~/.hermes/scripts/mc_version_pipeline.py` 生成，一个版本最多三件：
  26.4-snapshot-4_玩家向公告.md    正文（玩家向中文公告）
  26.4-snapshot-4_玩家向公告.pdf   排版好的 PDF
  26.4-snapshot-4_玩家向公告.png   长图

目录里还混着 `26_4_snapshot_4_推送.md` 这种 645 字节的推送文案，不是正文，
索引里单独标出来，免得模型拿它当公告内容读。

产物（都在同目录）：
  index.json  机器读
  index.md    人读

用法：python3 mc_announce_index.py [--quiet]
"""

import argparse
import json
import pathlib
import re
from datetime import datetime

ROOT = pathlib.Path.home() / "桌面/MinecraftFile/MC/版本更新公告"
OUT_JSON = ROOT / "index.json"
OUT_MD = ROOT / "index.md"

MAIN_SUFFIX = "_玩家向公告"
PUSH_SUFFIX = "_推送"


def version_key(name):
    """26.4-snapshot-4 → (26,4,5,4)，正式版 (26,4,9,0)。用于排序。"""
    m = re.fullmatch(r"(\d+)\.(\d+)(?:\.(\d+))?(?:-(snapshot|snap)-?(\d+)|-pre-?(\d+)|-rc-?(\d+))?", name)
    if not m:
        return (0, 0, 0, 0)
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
    if m.group(5):
        return (major, minor, 5, int(m.group(5)))
    if m.group(7):
        return (major, minor, 4, int(m.group(7)))
    if m.group(6):
        return (major, minor, 3, int(m.group(6)))
    return (major, minor, 9, patch)


def build():
    if not ROOT.is_dir():
        return []

    by_version = {}
    for f in ROOT.iterdir():
        if not f.is_file() or f.suffix not in (".md", ".pdf", ".png"):
            continue
        stem = f.stem
        if stem.endswith(PUSH_SUFFIX):
            ver = stem[: -len(PUSH_SUFFIX)].replace("_", "-")
            entry = by_version.setdefault(ver, {"version": ver})
            entry["push_note"] = f.name
            continue
        if not stem.endswith(MAIN_SUFFIX):
            continue
        ver = stem[: -len(MAIN_SUFFIX)]
        entry = by_version.setdefault(ver, {"version": ver})
        ext = f.suffix.lstrip(".")
        entry[ext] = f.name
        entry[f"{ext}_size"] = f.stat().st_size

    out = []
    for ver, entry in by_version.items():
        # 只收有正文的版本，纯推送文案没意义
        if "md" not in entry:
            continue
        out.append(entry)
    out.sort(key=lambda e: version_key(e["version"]), reverse=True)
    return out


def write(entries):
    ROOT.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(
        json.dumps(
            {
                "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "root": str(ROOT),
                "count": len(entries),
                "entries": entries,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )

    lines = [
        "# MC 版本更新公告产物索引",
        "",
        f"> 自动生成于 {datetime.now().strftime('%Y-%m-%d %H:%M')}，"
        f"共 {len(entries)} 个版本有玩家向公告。",
        f"> 目录：`{ROOT}/`",
        "> 一个版本最多三件：`.md` 正文（读这个回答）、`.pdf` 排版件（发附件用）、`.png` 长图。",
        "> 标了「仅 md」的是当时没生成 pdf/png，只能贴文字。",
        "",
    ]
    for e in entries:
        bits = []
        if "md" in e:
            bits.append(f"md {e.get('md_size', 0):,}B")
        if "pdf" in e:
            bits.append("pdf ✓")
        if "png" in e:
            bits.append("png ✓")
        if "pdf" not in e and "png" not in e:
            bits.append("**仅 md，没附件**")
        lines.append(f"- **{e['version']}** — {' / '.join(bits)}")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    entries = build()
    write(entries)
    if not args.quiet:
        print(f"索引已更新：{len(entries)} 个版本")
        print(f"  {OUT_JSON}")
        print(f"  {OUT_MD}")
        print()
        for e in entries[:10]:
            full = "全套" if ("pdf" in e and "png" in e) else ("仅md" if "pdf" not in e and "png" not in e else "部分")
            print(f"  {e['version']:22s} {full:6s} md={e.get('md_size', 0):,}B")


if __name__ == "__main__":
    main()

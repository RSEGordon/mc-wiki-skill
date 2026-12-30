#!/usr/bin/env python3
"""build_mc_glossary.py — 从官方源重建 Minecraft 中文术语表。

为什么要有这个脚本（2026-11-04 老板拍板）：
之前翻译数据散在四份文件里，谁都不是权威，也都没有更新机制，结果公告里出现了
「深冻洋」（官方是冰冻深海）、「劫毁兽」（官方是劫掠兽）这种跟游戏对不上的译名。
现在统一成一个流程、一份产物。

数据来源，按优先级：
  1. Mojang 官方语言文件 minecraft/lang/zh_cn.json
     从当前版本的 assetIndex 里取，带 SHA1 校验。这是游戏里真正显示的名字，
     也是唯一有版本概念的源 —— 每次 pipeline 跑之前先刷新它。
  2. zh.minecraft.wiki 简体变体（?variant=zh-cn）
     只用来补官方语言文件里还没有的（快照期新内容 wiki 反而比游戏文件超前），
     以及 entity/biome 之外的页面名。默认不抓，加 --with-wiki 才开。

产物：
  ~/桌面/MinecraftFile/mc_glossary_official.json
      { "English Name": "中文名", ... }
      下游脚本（mc_version_pipeline.py）读这一份。

用法：
  python3 build_mc_glossary.py              # 只刷官方语言文件
  python3 build_mc_glossary.py --with-wiki  # 顺带补 wiki（慢，几十秒）
  python3 build_mc_glossary.py --version 26.4-snapshot-7   # 指定版本
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

MC_ROOT = Path.home() / "桌面" / "MinecraftFile"
OUT_FILE = MC_ROOT / "mc_glossary_official.json"
CACHE_FILE = MC_ROOT / ".mc_lang_cache.json"
MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest.json"
ASSET_BASE = "https://resources.download.minecraft.net"
UA = {"User-Agent": "mc-glossary/1.0"}

# 只收这几类 key —— 物品/方块/实体/群系，正是公告用得上的
KEEP_PREFIXES = (
    "block.minecraft.",
    "item.minecraft.",
    "entity.minecraft.",
    "biome.minecraft.",
    "effect.minecraft.",
    "enchantment.minecraft.",
)
# 这些 key 不是名字（音效、提示语、UI 文案），跳过
SKIP_SUFFIX_PAT = re.compile(r"\.(desc|sound|subtitle|tooltip|info|name\..*)$")


def fetch(url: str, timeout: int = 60, attempts: int = 4) -> bytes:
    """带重试的 GET。国内直连 piston-meta 偶发 SSL 中断，一次失败不能当结论。"""
    last = None
    for i in range(attempts):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            if i < attempts - 1:
                time.sleep(3 * (i + 1))
    raise last  # type: ignore[misc]


def resolve_version(version: str | None) -> tuple[str, str]:
    """没指定版本就用 manifest 里最新的那个。返回 (版本号, 版本详情 URL)。"""
    manifest = json.loads(fetch(MANIFEST).decode())
    versions = manifest.get("versions", [])
    if not versions:
        raise RuntimeError("version_manifest 里没有版本")
    if version:
        for v in versions:
            if v["id"] == version:
                return v["id"], v["url"]
        raise RuntimeError(f"manifest 里找不到 {version}")
    latest = versions[0]
    return latest["id"], latest["url"]


def fetch_lang(version: str | None) -> tuple[str, dict]:
    """拉指定版本的官方 zh_cn 语言文件。"""
    ver, meta_url = resolve_version(version)
    meta = json.loads(fetch(meta_url).decode())
    asset_url = meta["assetIndex"]["url"]
    index = json.loads(fetch(asset_url).decode())
    obj = index.get("objects", {}).get("minecraft/lang/zh_cn.json")
    if not obj:
        raise RuntimeError(f"{ver} 的 assetIndex 里没有 zh_cn.json")
    h = obj["hash"]
    raw = fetch(f"{ASSET_BASE}/{h[:2]}/{h}", timeout=90)
    if hashlib.sha1(raw).hexdigest() != h:
        raise RuntimeError("zh_cn.json SHA1 校验失败")
    return ver, json.loads(raw.decode("utf-8"))


def key_to_name(key: str) -> str | None:
    """entity.minecraft.wither_skeleton → Wither Skeleton"""
    if not key.startswith(KEEP_PREFIXES):
        return None
    if SKIP_SUFFIX_PAT.search(key):
        return None
    bare = key.split(".", 2)[2]           # wither_skeleton
    if bare.startswith("music_disc_"):
        return "Music Disc"                # 唱片名都统一成 Music Disc
    return " ".join(w.capitalize() for w in bare.split("_"))


def build_from_lang(lang: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, zh in lang.items():
        if not isinstance(zh, str) or not zh.strip():
            continue
        name = key_to_name(key)
        if not name:
            continue
        # 同一个英文名取第一条（music_disc_* 会撞很多次，用 setdefault 保住第一个）
        out.setdefault(name, zh.strip())
    return out


WIKI_EXTRA = [
    # 官方语言文件里还没有、但公告会写到的（快照期 wiki 比游戏文件超前）
    "Calcite Pillar", "Calcite Slab", "Calcite Stairs", "Calcite Wall",
    "Polished Calcite", "Polished Calcite Bricks", "Polished Calcite Slab",
    "Polished Calcite Stairs", "Polished Calcite Wall",
    "Calcite Bricks", "Amethyst Geode", "Powder Snow", "Igloo", "Debug World",
    "Deep Frozen Ocean", "Frozen Ocean", "Frozen River", "Frozen Peaks",
    "Jagged Peaks", "Snowy Slopes", "Snowy Plains", "Ice Spikes", "Pale Garden",
]


def fetch_wiki_name(term: str) -> str | None:
    """取 zh.minecraft.wiki 的简体标题。必须带 variant=zh-cn，否则吐繁体台版。"""
    url = "https://zh.minecraft.wiki/w/" + urllib.parse.quote(term.replace(" ", "_")) + "?variant=zh-cn"
    try:
        html = fetch(url, timeout=25, attempts=2).decode("utf-8", "ignore")
    except Exception:
        return None
    m = re.search(r"<title>([^<]*)</title>", html)
    if not m:
        return None
    t = m.group(1).replace(" - 中文 Minecraft Wiki", "").strip()
    if not t or "找不到" in t or t.startswith("重定向"):
        return None
    return t


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", help="指定 MC 版本，默认 manifest 里最新的")
    ap.add_argument("--with-wiki", action="store_true", help="顺带补 wiki 独有的条目（慢）")
    args = ap.parse_args()

    print(f"官方语言文件…", end=" ", flush=True)
    ver, lang = fetch_lang(args.version)
    print(f"{ver} 拿到 {len(lang)} 条")

    glossary = build_from_lang(lang)
    print(f"过滤后得到 {len(glossary)} 个可译名")

    if args.with_wiki:
        print(f"补 wiki（{len(WIKI_EXTRA)} 个候选）…", end=" ", flush=True)
        added = 0
        for term in WIKI_EXTRA:
            if term in glossary:
                continue
            zh = fetch_wiki_name(term)
            if zh:
                glossary[term] = zh
                added += 1
            time.sleep(0.35)
        print(f"补了 {added} 个")

    # 保留之前手工确认过、但两个源都没有的（人工兜底，别被自动流程冲掉）
    manual = MC_ROOT / "mc_glossary_manual.json"
    if manual.is_file():
        try:
            extra = json.loads(manual.read_text(encoding="utf-8"))
            n = 0
            for k, v in extra.items():
                if k not in glossary:
                    glossary[k] = v
                    n += 1
            if n:
                print(f"人工补充 {n} 个（来自 mc_glossary_manual.json）")
        except Exception as e:
            print(f"⚠️ 读 mc_glossary_manual.json 失败: {e}")

    # ── 中→英 索引（给查 wiki 页面用）──────────────────────────────
    # 旧的 wiki_zh_en_mapping.json 是「中文 wiki 页面名 → 英文页名」的全站索引，
    # 九千多条，八成是版本号/活动/披风这类，不是译名。它跟 terms 用途不同但同源，
    # 合成一份文件省得两边各维护一份、其中一份悄悄过期。
    wiki_index: dict[str, str] = {}
    # 先读回上一次的 wiki_index —— 周更 cron 会往里增量写，这里不能把它覆盖掉
    if OUT_FILE.is_file():
        try:
            prev = json.loads(OUT_FILE.read_text(encoding="utf-8"))
            wiki_index.update(prev.get("wiki_index") or {})
            print(f"读回现有 wiki_index {len(wiki_index)} 条")
        except Exception:
            pass
    legacy = MC_ROOT / "wiki_zh_en_mapping.json"
    if legacy.is_file():
        try:
            raw = json.loads(legacy.read_text(encoding="utf-8"))
            for zh, en in raw.items():
                val = en.get("en_page") if isinstance(en, dict) else en
                if isinstance(zh, str) and isinstance(val, str) and zh.strip() and val.strip():
                    wiki_index[zh.strip()] = val.strip()
            print(f"合并 wiki_index {len(wiki_index)} 条（来自 {legacy.name}）")
        except Exception as e:
            print(f"⚠️ 读 {legacy.name} 失败: {e}")
    # 官方译名反推一遍补漏（英文名 → 中文名 的逆）
    for en, zh in glossary.items():
        wiki_index.setdefault(zh, en)

    # ── 俗称（玩家叫法）────────────────────────────────────────────
    slang: dict[str, list[str]] = {}
    slang_src = Path.home() / "桌面" / "RSEGordon" / "MC_zh_cn_mapping.json"
    if slang_src.is_file():
        try:
            raw = json.loads(slang_src.read_text(encoding="utf-8"))
            for en, v in raw.items():
                if isinstance(v, dict):
                    words = v.get("slang") or []
                    zh = v.get("zh_title") or glossary.get(en)
                    if zh and words:
                        slang.setdefault(zh, [])
                        for w in words:
                            if w not in slang[zh]:
                                slang[zh].append(w)
            print(f"合并俗稱 {len(slang)} 个词条")
        except Exception as e:
            print(f"⚠️ 读俗称库失败: {e}")

    payload = {
        "_meta": {
            "source": "Mojang official zh_cn.json",
            "version": ver,
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "with_wiki": bool(args.with_wiki),
            "count": len(glossary),
            "wiki_index_count": len(wiki_index),
            "slang_count": len(slang),
            "note": "terms=英→中（翻译用）; wiki_index=中→英（查 wiki 页用）; slang=中→俗称",
        },
        "terms": dict(sorted(glossary.items())),
        "wiki_index": dict(sorted(wiki_index.items())),
        "slang": dict(sorted(slang.items())),
    }
    OUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n写入 {OUT_FILE}（{len(glossary)} 条，版本 {ver}）")

    # 抽查几个高频的，确认产物是对的
    spot = ["Skeleton", "Zombie", "Ravager", "Zoglin", "Frostbite",
            "Deep Frozen Ocean", "Snowy Slopes", "Calcite"]
    print("\n抽查：")
    for s in spot:
        print(f"  {s:<22} {glossary.get(s, '（不在表里，保留英文）')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

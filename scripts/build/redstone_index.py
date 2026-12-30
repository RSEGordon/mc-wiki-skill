#!/usr/bin/env python3
"""从 Redstone/articles/ 各篇 frontmatter 生成 README-INDEX.md"""
import re
from pathlib import Path

ROOT = Path.home() / '桌面/MinecraftFile/Redstone/articles'
OUT = ROOT / 'README-INDEX.md'


def parse(p: Path):
    txt = p.read_text(encoding='utf-8')
    head = txt.split('\n---', 1)[0] if txt.startswith('---') else ''
    title = re.search(r'^# (.+)$', txt, re.M)
    src = re.search(r'^来源: (.+)$', head, re.M)
    conf = re.search(r'^可信度: (.+)$', head, re.M)
    return {
        'file': p,
        'title': title.group(1).strip() if title else p.stem,
        'src': (src.group(1).strip() if src else '未标注'),
        'conf': (conf.group(1).strip() if conf else '未标注'),
        'lines': len(txt.splitlines()),
    }


def main():
    cats = sorted([d for d in ROOT.iterdir() if d.is_dir()])
    lines = ['# 红石资料库 · 篇目索引', '',
             '由 `~/.hermes/bin/redstone_index.py` 从各篇 frontmatter 生成，别手改。', '']
    total = 0
    empty = []
    for cat in cats:
        arts = sorted(cat.glob('*.md'))
        lines.append(f'## {cat.name}（{len(arts)} 篇）')
        lines.append('')
        if not arts:
            empty.append(cat.name)
            lines.append('_待补_')
            lines.append('')
            continue
        lines.append('| 篇名 | 来源 | 可信度 | 行数 |')
        lines.append('|---|---|---|---|')
        for a in arts:
            d = parse(a)
            lines.append(f"| [{d['title']}]({cat.name}/{a.name}) | {d['src'][:52]} | {d['conf'][:24]} | {d['lines']} |")
            total += 1
        lines.append('')
    lines.insert(4, f'**共 {total} 篇 / {len(cats)} 类**，空分类 {len(empty)} 个：{("、".join(empty) or "无")}\n')
    OUT.write_text('\n'.join(lines), encoding='utf-8')
    print(f'写了 {OUT}，{total} 篇，空分类 {len(empty)} 个')


if __name__ == '__main__':
    main()

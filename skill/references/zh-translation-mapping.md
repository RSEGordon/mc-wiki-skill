# 中文名翻译映射速查（2026-06-07 实测沉淀）

## 文件位置（4 个）

| 路径 | 条数 | 格式 | 用途 |
|---|---|---|---|
| `~/桌面/MinecraftFile/wiki_zh_en_mapping_reverse.json` | **5,218** | `{"EnglishName": "中文名"}` 简单 dict | **主用**（英→中） |
| `~/桌面/MinecraftFile/wiki_zh_en_mapping.json` | 8,575 | `{"中文": {"zh_title": "...", "mcid_dict": "..."}}` 嵌套 dict | 备用（**值是 dict 不是 str**，要 `val["zh_title"]` 取） |
| `~/桌面/MCWiki-KB-Package/wiki_zh_en_mapping.json` | 8,528 | 同上 | 副本 |
| `~/桌面/RSEGordon/MC_zh_cn_mapping.json` | 3,808 | 英文/中文混合 key | 备份 |

**SKILL 之前写的 `~/桌面/MinecraftFile/MCWiki/zh_en_mapping.json` 不存在**——2026-06-07 实测 `MCWiki/` 子目录找不到。

## 标准查找流程（按顺序）

### 1. rev 精确匹配
```python
with open(".../wiki_zh_en_mapping_reverse.json") as f:
    rev = json.load(f)
if name in rev:
    return rev[name]
```

### 2. rev 大小写不敏感
```python
rev_lower = {k.lower(): v for k, v in rev.items()}
if name.lower() in rev_lower:
    return rev_lower[name.lower()]
```

### 3. 拼接匹配（**关键**）
按 rev 键长度倒序匹配最长前缀，剩余 token 保留英文：

```python
def get_zh_concat(name, rev):
    parts_zh = []
    remaining = name
    sorted_keys = sorted(rev.keys(), key=len, reverse=True)
    while remaining.strip():
        matched = None
        for k in sorted_keys:
            if k in remaining:
                idx = remaining.find(k)
                end = idx + len(k)
                # 词边界
                if (idx == 0 or not remaining[idx-1].isalpha()) and (end == len(remaining) or not remaining[end].isalpha()):
                    matched = (idx, end, rev[k])
                    break
        if matched:
            parts_zh.append(matched)
            remaining = remaining[:matched[0]] + " " * (matched[1] - matched[0]) + remaining[matched[1]:]
        else:
            m = re.search(r"\S+", remaining)
            if not m: break
            parts_zh.append((m.start(), m.end(), m.group()))
            remaining = remaining[:m.start()] + " " * (m.end() - m.start()) + remaining[m.end():]
        remaining = remaining.strip()
    parts_zh.sort(key=lambda x: x[0])
    return "".join(p[2] for p in parts_zh)
```

**示例**：
- `Camel Husk Spawn Egg` → `骆驼尸壳` + `Spawn Egg` → `刷怪蛋` → `骆驼尸壳刷怪蛋`
- `Pale Oak Stairs` → `Pale Oak` + `Stairs` → `苍白橡树` + `楼梯` → `苍白橡树楼梯`
- `Exposed Copper Chest` → `Exposed` + `Copper Chest` → `暴露` + `铜箱子` → `暴露铜箱子`

### 4. EXTRA_TERMS 手动表（**mapping JSON 没有的 1.21+ 新词**）
```python
EXTRA_TERMS = {
    # 基础方块部件
    "Log": "原木", "Wood": "木头", "Stairs": "楼梯", "Slab": "台阶",
    "Wall": "墙", "Bricks": "砖块", "Chiseled": "雕纹", "Brick": "砖",
    # 铜氧化
    "Exposed": "暴露", "Weathered": "风化", "Oxidized": "氧化",
    "Waxed": "上蜡的", "Stripped": "去皮",
    # 颜色（基础）
    "White": "白色", "Black": "黑色", "Brown": "棕色", "Red": "红色",
    "Orange": "橙色", "Yellow": "黄色", "Lime": "黄绿色", "Green": "绿色",
    "Cyan": "青色", "Light Blue": "淡蓝色", "Blue": "蓝色", "Magenta": "品红色",
    "Purple": "紫色", "Pink": "粉色", "Light Gray": "淡灰色", "Gray": "灰色",
    # 木头变体
    "Oak": "橡树", "Birch": "白桦", "Spruce": "云杉", "Jungle": "丛林",
    "Acacia": "金合欢", "Dark Oak": "深色橡树", "Crimson": "绯红", "Warped": "诡异",
    "Mangrove": "红树", "Bamboo": "竹", "Cherry": "樱花",
    # 1.21+ 材质
    "Pale Oak": "苍白橡树", "Pale": "苍白", "Resin": "树脂",
    # 杂
    "Polished": "磨制", "Happy Ghast": "快乐恶魂", "Cactus": "仙人掌",
    "Wooden": "木",
    # 26.2 新方块基础词
    "Sulfur": "硫黄", "Cinnabar": "朱砂", "Potent Sulfur": "烈性硫黄",
    "Sulfur Spike": "硫黄尖锥",
    # 26.2 新方块衍生 (Sulfur + X 形式)
    "Sulfur Stairs": "硫黄楼梯", "Sulfur Slab": "硫黄台阶", "Sulfur Wall": "硫黄墙",
    "Sulfur Bricks": "硫黄砖块", "Chiseled Sulfur": "雕纹硫黄",
    "Sulfur Brick": "硫黄砖", "Sulfur Brick Stairs": "硫黄砖楼梯",
    "Sulfur Brick Slab": "硫黄砖台阶", "Sulfur Brick Wall": "硫黄砖墙",
    "Polished Sulfur": "磨制硫黄", "Polished Sulfur Stairs": "磨制硫黄楼梯",
    "Polished Sulfur Slab": "磨制硫黄台阶", "Polished Sulfur Wall": "磨制硫黄墙",
    # 26.2 朱砂系列
    "Cinnabar Stairs": "朱砂楼梯", "Cinnabar Slab": "朱砂台阶", "Cinnabar Wall": "朱砂墙",
    "Cinnabar Bricks": "朱砂砖块", "Chiseled Cinnabar": "雕纹朱砂",
    "Cinnabar Brick": "朱砂砖", "Cinnabar Brick Stairs": "朱砂砖楼梯",
    "Cinnabar Brick Slab": "朱砂砖台阶", "Cinnabar Brick Wall": "朱砂砖墙",
    "Polished Cinnabar": "磨制朱砂", "Polished Cinnabar Stairs": "磨制朱砂楼梯",
    "Polished Cinnabar Slab": "磨制朱砂台阶", "Polished Cinnabar Wall": "磨制朱砂墙",
    # 26.2 物品
    "Bucket of Sulfur Cube": "桶装硫方怪",
}
```

**注意**：EXTRA_TERMS 必须**覆盖** rev_map（用 `rev_map_full[k] = v`），否则 `Sulfur → "Sulfur"`（rev 错的）会盖掉 `Sulfur → "硫黄"`（正确的）。

### 5. KB zh_title 兜底
```python
import chromadb
client = chromadb.PersistentClient(path="/桌面/MinecraftFile/Base/chroma_db")
coll = client.get_collection("minecraft_wiki_v3")
r = coll.get(where={"title": name}, limit=1, include=["metadatas"])
if r["metadatas"]:
    return r["metadatas"][0].get("zh_title", "")
```

**仅在 1-4 都失败时用**。KB chunking 会丢 infobox（stack size / 衍生方块名都拿不到），且 KB 主要是为语义搜索不是翻译表。

## 合并策略

```python
rev_map_full = dict(rev_map)  # rev 优先
for k, v in EXTRA_TERMS.items():
    rev_map_full[k] = v  # EXTRA 覆盖（手动维护的更准）
```

## NBT 后缀处理

`Enchanted Book[&7Lunge I]` / `Creaking Spawn Egg Revision 1` 之类的**方括号内容不要剥**——`&7` 是 MC 颜色代码 wiki 格式。

```python
def get_zh(name):
    base = re.sub(r"\[.*?\]$", "", name).strip()
    suffix = name[len(base):] if len(base) < len(name) else ""
    # ... 查找逻辑查 base
    return zh + suffix
```

## 翻译覆盖率（2026-06-07 实测 216 个名字）

| 阶段 | 命中数 | 命中率 |
|---|---|---|
| 1+2 rev 精确+大小写不敏感 | ~150 | 70% |
| 3 拼接匹配 | ~50 | +23% |
| 4 EXTRA_TERMS | ~15 | +7% |
| 5 KB 兜底 | 0 | 0% |
| **总计** | **216/216** | **100%** |

**3 个未在 mapping 里、靠 EXTRA_TERMS 覆盖的特例**：
- `Bucket of Sulfur Cube`（"Bucket of" 是连词中文无对应，EXTRA 直接给"桶装硫方怪"）
- `Sulfur` / `Cinnabar`（26.2 新方块基础词，EXTRA 给"硫黄" / "朱砂"）
- 26.2 所有衍生（Stairs/Slab/Wall/Brick/Chiseled/Polished × Sulfur/Cinnabar = 30+ 个，EXTRA 全部覆盖）

## 禁忌

- ❌ **不要用 KB metadata 的 zh_title 当首选**——KB 主要是为语义搜索，不是翻译表
- ❌ **不要用 KB 拼方块/物品名**——KB chunk 文本里 infobox 段被切坏，stack size / 衍生方块等数据全丢
- ❌ **不要相信 `MCWiki/` 子目录路径**——它不存在
- ❌ **不要把 mapping JSON 当成 dict 操作**时忘记 `val["zh_title"]`——它的 value 是嵌套 dict

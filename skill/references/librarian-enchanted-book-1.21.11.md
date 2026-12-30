# Librarian 附魔书交易机制(vanilla 1.21.11)

> **来源核对**:Minecraft Wiki (Librarian / Trading / Enchanted Book) + za3k 概率博客 + Mojang 源码(VillagerTrades.java)
> **版本**:Java Edition 1.21.11 (Mounts of Mayhem),Bedrock 通用
> **前提**:Villager Trade Rebalance 实验**默认关闭**(老板 6-21 反馈:这是可选实验,**不是**默认机制)

---

## 1. 总览

- **可交易附魔书总数**:**40 种**
- **MC 全部附魔**:**43 种**
- **不能交易**:**3 种**(Swift Sneak / Soul Speed / Wind Burst)

## 2. 5 个村民等级与附魔书概率(Java)

| 等级 | 名称 | 所需经验 | 附魔书概率 |
|------|------|---------|------|
| Novice | 新手 | 0 | 67% |
| Apprentice | 学徒 | 10 | 67% |
| Journeyman | 熟练 | 70 | 67% |
| Expert | 专家 | 150 | 50% |
| Master | 大师 | 250 | **不再出附魔书** |

**关键事实**:附魔书只在前 4 档出现。Master 档给蜡烛/灯笼/指南针/钟。

## 3. 核心随机公式(源码层)

源码:`net.minecraft.world.entity.npc.VillagerTrades.EnchantBookForEmeralds`

```java
// Step 1: 附魔从 40 选 1 均匀随机
enchant = random(40_enchant_pool);

// Step 2: 等级从 1..max_level 均匀随机(不是固定 max)
level = random(1..max_level);

// Step 3: 价格从对应区间均匀随机
price = random(min..max);

// 价格公式
min = 5 + 3 * level
max = 19 + 13 * level
cap = min(64, max)  // V 级封顶

// Treasure 附魔价格 ×2
if (is_treasure) price *= 2;
```

**核心要点**:等级是均匀分布,**不是固定 max**。
- Efficiency V 出现概率 = 1/40(种类) × 1/5(等级) = 1/200
- 同一本书的 I-V 等级概率相同(各 1/5 在出该书的前提下)

## 4. 价格区间表

| 等级 | 最低价 | 最高价 | 实际范围 | 区间宽 |
|------|--------|--------|---------|--------|
| I | 5 | 19 | 5–19 | 15 |
| II | 8 | 32 | 8–32 | 25 |
| III | 11 | 45 | 11–45 | 35 |
| IV | 14 | 58 | 14–58 | 45 |
| V | 17 | 71 | 17–**64** | 48(封顶) |

**V 级封顶细节**:V 级理论 max 是 71,但硬封顶 64。意味着 **64 绿宝石买 Efficiency V 是 8 倍概率**(原 1/55 → 实际 8/55)。

## 5. 40 种可交易附魔分类

### ⚔️ 武器 (7)
- Sharpness V
- Smite V
- Bane of Arthropods V
- Fire Aspect II
- Knockback II
- Looting III
- Sweeping Edge III(Java only)

### 🪓 工具 (5)
- Efficiency V
- Unbreaking III
- Fortune III
- Silk Touch I
- Mending I

### 🛡️ 盔甲 (10)
- Protection IV
- Blast Protection IV
- Fire Protection IV
- Projectile Protection IV
- Feather Falling IV
- Thorns III
- Aqua Affinity I
- Respiration III
- Depth Strider III
- Frost Walker II

### 🏹 弓 / 弩 (7)
- Power V
- Punch II
- Flame I
- Infinity I
- Multishot I
- Piercing IV
- Quick Charge III

### 🔱 三叉戟 (4)
- Loyalty III
- Impaling V
- Riptide III
- Channeling I

### 🎣 钓鱼竿 (2)
- Luck of the Sea III
- Lure III

### ⚔️ 重锤 (2,1.21 新增)
- Density V
- Breach IV

### 🌐 诅咒 / 通用 (3)
- Curse of Binding I
- Curse of Vanishing I
- Swift Sneak III(❌ 不可交易,但属诅咒类)

## 6. 3 个不能交易的附魔

| 附魔 | 最大等级 | 唯一获取方式 |
|------|---------|------|
| **Swift Sneak**(迅捷潜行) | III | 远古城市(Ancient City)箱子 |
| **Soul Speed**(灵魂疾行) | III | 猪灵以物易物(Piglin bartering) |
| **Wind Burst**(疾风爆发) | III | 试炼密室(Trial Chambers)战利品循环 |

**灵魂疾行特殊说明**:属 Treasure 附魔,但 **Librarian 完全不卖**(源码层被 treasure_only 标记 + 其他标记过滤,跟 Swift Sneak / Wind Burst 不同)。

## 7. 4 个 Treasure 附魔(价格 ×2)

Mending / Frost Walker / Curse of Binding / Curse of Vanishing 这 4 个属 Treasure,价格 ×2。

## 8. 折扣机制

### 治愈折扣(Curing)
- 首次治愈 → 永久 -20 绿宝石
- 价格 ≤21 时 → 变 1 绿宝石
- ⚠️ **1.20.2 改动**:同一村民重复治愈**不再叠加**额外折扣
- 流程:扔虚弱药水 + 喂金苹果 → 转为普通村民

### 村庄英雄(Hero of the Village)
- 袭击胜利后获得,临时 -30%
- 每升一级额外 -6.25%
- 与治愈折扣可叠加(生效期间)

## 9. 全收集村民数概率(za3k coupon collector 模型)

| 目标 | 需要的村民数(平均) |
|------|------|
| 集齐 40 种(任意等级) | **257** |
| 集齐 40 种 max level | **933** |
| 集齐 40 种 max + 最低价(无折扣) | **45,594** |
| 治愈后集齐 max + 最低价 | **2,741** |

**概率公式**:
- 基础 = 1/40(种类)
- 多级附魔 max 概率 = 1/(40 × max_level)
- Sharpness V = 1/(40 × 5) = 1/200

## 10. Reroll 重置机制

**核心规则**:**不交易 → 破坏 lectern → 重置 → 新附魔**;一旦交易 1 次,该 villager 锁定。

### 5 种重置方法
1. 拿新村民(繁殖/移动/杀掉旧的)
2. 手动破坏 lectern(职业方块)
3. 阻挡村民到 lectern 的路径(每日最多 2 次)
4. 把 lectern 移到远处(**Java 不可**)
5. 把村民搬 48+ 方块远

**最稳做法**:活塞上下推村民(~5 分钟/次),za3k 实测用 ~50 个 villager 维持流水线。

## 11. Villager Trade Rebalance 实验(可选)

⚠️ **不要**把它当成默认机制!这是 1.20.2+ 引入的**实验功能**,玩家需在创造世界或服务器配置里**手动开启**。

**改版后**:
- 7 大村庄生物群系各自有专属附魔池
- 每个生物群系有 1 个"Master 专属"附魔(只在 Master 档出现)

| 生物群系 | Master 专属 | 其他附魔 |
|---------|-----------|---------|
| Plains | Protection III | Smite V, Punch II, Bane of Arthropods V |
| Desert | Efficiency III | Fire Protection IV, Infinity, Thorns III |
| Savanna | Sharpness III | Knockback II, Curse of Binding, Sweeping Edge III |
| Taiga | Fortune II | Blast Protection IV, Fire Aspect II, Flame I |
| Snowy | Silk Touch | Looting III, Aqua Affinity, Frost Walker II |
| Swamp | Mending | Depth Strider III, Respiration III, Curse of Vanishing |
| Jungle | Unbreaking II | Power V, Feather Falling IV, Projectile Protection IV |

**注**:Swamp 和 Jungle village **不自然生成**,需治愈僵尸村民或在该生物群系繁殖。

**老板 6-21 反馈**(关键):"新机制不是可以选择开启的实验性功能吗" — GG Servers 那篇博客把 Rebalance 实验当成"1.21.6 新版默认"是**误导**,老板纠正过我。

---

## 12. 验证清单(下次答题前)

答 Librarian 附魔书相关题前:
- [ ] 走 ChromaDB 查(知识题必走,按 skill 规则 C)
- [ ] 走 1.21.1 / 26.1.2 / 26.2-snap7 源码查 VillagerTrades.java
- [ ] **不**走 web_search 拼凑(如已走,事后用 KB + 源码验证)
- [ ] **不**混淆 Rebalance 实验与默认机制(老板 6-21 明确反馈)
- [ ] 数据标注版本号 + 实验开关状态
- [ ] 区分 Bedrock / Java 差异(部分附魔只 Java 有)

---

## 来源

- Minecraft Wiki - Librarian: https://minecraft.wiki/w/Librarian
- Minecraft Wiki - Trading: https://minecraft.wiki/w/Trading
- Minecraft Wiki - Enchanted Book: https://minecraft.wiki/w/Enchanted_Book
- za3k 概率模型: https://blog.za3k.com/minecraft-villager-trading-halls-probability-math
- Mojang 源码: net/minecraft/world/entity/npc/VillagerTrades.java
- GG Servers(部分误导信息): https://ggservers.com/knowledgebase/article/librarian-villagers-enchantments-in-minecraft-1-21-6

**生成时间**:2026-06-21(老板要求 PDF + 长图时沉淀)
**沉淀原因**:6-21 session 中我先用 web_search 拼数据,后老板纠正 1.21.6 Rebalance 实验描述错误。完整 vanilla 1.21.11 数据值得沉淀为 references,避免下次重走。

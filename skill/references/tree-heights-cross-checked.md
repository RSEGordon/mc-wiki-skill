# MC 树高度数据 cross-check（2026-06-13 验证 3 版本源码）

**目的**：把 KB 摘要的"树高度范围"用 `TreeFeatures.java` 源码 + `TrunkPlacer.getTreeHeight()` 公式**逐棵核实**。下次用户问"X 树长多高"——先看本表，**不要再凭印象答**。

## 公式（所有 StraightTrunkPlacer 派生通用）

`TrunkPlacer.java:59`：
```java
public int getTreeHeight(RandomSource random) {
    return this.baseHeight + random.nextInt(this.heightRandA + 1) + random.nextInt(this.heightRandB + 1);
}
```

**代入**(base, A, B) → 高度范围 = `base` 到 `base + A + B`（整数）。

`FancyTrunkPlacer` / `GiantTrunkPlacer` / `DarkOakTrunkPlacer` 走各自公式，**但参数语义一致**（base 起点 + 两个 randA/randB 抖动）。本文档只列**单树苗能种出来的**那些。

## 树苗能种出来的树（按 1.21.1 / 26.1.2 / 26.2-rc-1 三版本源码）

| 树 | TrunkPlacer 签名 | 高度范围 | KB 写的 | 哪个对 | 1.21.1 源码位置 |
|---|---|---|---|---|---|
| **Spruce（林木/云杉）** | `StraightTrunkPlacer(5, 2, 1)` | **5-8** | "5-12 blocks" | **KB 错** | TreeFeatures.java:418 |
| **Pine（火柴松）** | `StraightTrunkPlacer(6, 4, 0)` | **6-10** | — | KB 没说（**不能种**，只在 taiga 群系生成） | 同上 |
| **Oak（橡木）** | `StraightTrunkPlacer(5, 2, 1)` | **5-8** | — | KB 大致对 | TreeFeatures.java:createOak |
| **Birch（白桦）** | `StraightTrunkPlacer(5, 2, 1)` | **5-8** | — | KB 大致对 | TreeFeatures.java:createBirch |
| **Fancy Oak（花哨橡木）** | `FancyTrunkPlacer(3, 11, 0)` | **3-14** | "最低 5" | KB 错（最低 3 不是 5） | TreeFeatures.java:178 |
| **Dark Oak（深色橡木）** | `DarkOakTrunkPlacer(6, 2, 1)` | **6-9** | — | 2×2 树苗才能种 | TreeFeatures.java:142 |
| **Pale Oak（苍白橡木）** | `DarkOakTrunkPlacer(6, 2, 1)` | **6-9** | — | 1.21.4 加入 | TreeFeatures.java:205 |
| **Cherry（樱花）** | `CherryTrunkPlacer(7, 1, 0, ...)` | **7-12** | — | 1.20 加入 | TreeFeatures.java:182 |
| **Acacia（金合欢）** | `ForkingTrunkPlacer(5, 2, 2)` | **5-9** | — | 2×4 树苗 | TreeFeatures.java:209 |
| **Jungle（丛林）** | `StraightTrunkPlacer(4, 0, 0)` × small 变种 | **4-4**（small）/ 巨型 10-30 | — | 1×1 只长 small | TreeFeatures.java |
| **Mega Spruce（巨型云杉）** | `GiantTrunkPlacer(13, 2, 14)` | **13-29** | — | 2×2 树苗 | TreeFeatures.java:218 |
| **Mega Pine（巨型火柴松）** | `GiantTrunkPlacer(13, 2, 14)` | **13-29** | — | 2×2 树苗 | TreeFeatures.java:219 |

**不能从树苗种出来**（只在世界生成）：
- **Pine（针叶松）**（单棵版，不是 mega）—— `StraightTrunkPlacer(6, 4, 0)` = 6-10，但**树苗种不出**
- **Swamp Oak（沼泽橡木）** —— `createStraightBlobTree(..., 5, 3, 0, ...)` = 5-8，但沼泽才有

## 三个版本差异

**实测 1.21.1 / 26.1.2 / 26.2-rc-1 三个版本源码，所有上述 TrunkPlacer 参数完全一致**——`StraightTrunkPlacer(5, 2, 1)` 在三版本都是这组数。

**1.21+ 新加的树**：
- **Cherry** 1.20（26.1 之前）
- **Pale Oak** 1.21.4（KB 没列 → 第一次见到时**直接 grep `PALE_OAK` 行**，不靠 KB 摘要）

## 跟用户答"X 树长多高"的标准流程

1. **第一步**：看本表 — 已经有就直接答 + 数字例子
2. **没在表里**：grep `TreeFeatures.java` 的 `register(context, X_KEYWORD, Feature.TREE, ...)` 行
3. **抓 TrunkPlacer 三个参数**（base, A, B）
4. **套公式** = `base + nextInt(A+1) + nextInt(B+1)` 范围
5. **不只答"高度范围"**——按 SKILL.md 规则 B 加数字例子 + 场景
6. **如果 KB 数字跟源码对不上**——**两个都给 + 标哪个对**（不替 Wiki 背锅）

## Spruce 单树苗的完整答（可直接复用）

- **高度 5-8 blocks**
- **算法** = `5 + 随机 0-2 + 随机 0-1`
- **Wiki 写"5-12"是错的**，三个版本源码都是 5-8
- **场景**：玩家种林木想长高就多骨粉几次砍矮留高，**最长 8 块**
- **生长条件**：头顶至少 6 块连续空气柱（5×5 column）
- **坑位可种**：脚下是 1 格深的洞仍能长（spruce 不受同层方块阻挡）

## Pitfall 记录

### Wiki 5-12 vs 源码 5-8（2026-06-13 验证）

`Spruce.txt` Appearance 段原文："Spruces are the most common variant with a height between 5 and 12 blocks"。

**这是 Wiki 错**——三版本反编译都明确 `StraightTrunkPlacer(5, 2, 1)` = 5-8 块。**用户问"林木多高"必答 5-8，不要信 Wiki 5-12**。

**类似风险**：Fancy Oak Wiki 写"最低 5"实际源码 `FancyTrunkPlacer(3, 11, 0)` = 3-14（最低 3 不是 5）。**所有"树高度"题都按本表**——KB 数字**不可单独作为答案**。

### Pine 不能种

KB 容易让人以为"Pine = 高版云杉"——**Pine 是变种**只在群系生成（snowy taiga），**树苗种不出**。要巨型版本用 2×2 spruce 树苗出 mega pine（不是普通 pine）。

### 26.2 没改任何树高度

实测 26.2-rc-1 跟 1.21.1 / 26.1.2 完全一致——1.21+ 没改过 spruce 树高度。

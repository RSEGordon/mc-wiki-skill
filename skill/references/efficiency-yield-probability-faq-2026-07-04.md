# MC 产量/效率/概率题答题模板 + 反模式（2026-07-04 实战立）

**适用场景**：老板问"X farm 一小时能产多少 Y"、"Z 的理论上限"、"spawn 概率 / cap / chunk 关系"类**数字 / 概率 / 产量问题**。

**典型实战**：7-04 老板问"沙漠兔场单玩家 + Looting III + 每秒处死，每小时产物" → 老板同 session **3 次纠错**：
1. "你别管我有多少 chunk，反正最多就是 10 个" → 我错把 cap 算成每 chunk 独立
2. "所以总的效率是？" → 我又回头乱补上限
3. "我让你去搜兔子的生成逻辑，小兔子不会有掉落物" → 我又漏掉 baby rabbit 不掉物 + valid spawn 失败率

**根因**（3 次反模式同型）：**先答"理论上限 / cap × freq"再答"实际折扣"——顺序反了**。

---

## ✅ 正确答题 5 段（顺序不能换）

### 1. L1 fact 直答（限定条件 + 数量级 + 上限）

不绕"理论最高" → **先答"约束条件下的天花板"**。

```
在 [biome] [单 cap=10] [Looting III] [立刻清零] 假设下，
上限 ≈ N 只/h ≈ X 兔肉 / Y 兔皮 / Z 兔脚（这已经是天花板，下调是必然的）。
```

### 2. 数字例子（至少给均值 / 上下界）

| 项 | 值 | 来源 |
|---|---|---|
| cap | 10 / 9×9 chunk | `MobCategory.java` CREATURE 行 |
| spawn cycle | 400 ticks = 20s | `ServerChunkCache.java:387` |
| rabbit group (desert) | min=2 max=3 weight=12 | `desert.json` |
| 每轮期望兔数（单 chunk）| 0.1 × 2.5 = 0.25 | weight × prob |
| 每轮实际刷出 | min(期望总数, cap) | **cap 共享，不分 chunk 重数** |

### 3. 必须扣的 N 类折扣

**这一节是 7-04 实战拍板的——老板原话"不一定每次都能刷 10 只"、"小兔子不会有掉落物"**：

| 折扣项 | 默认值 | 来源 |
|---|---|---|
| **baby 不掉物** | rabbit 25% baby | Wiki `Spawn Egg` 表 |
| **valid spawn 失败** | 0.3-0.5 倍（找不到草/沙等方块卡掉）| 现实经验值 |
| **chunk eligibility** | 仅 17×17 内 9×9 eligible | Wiki |
| **desert 占玩家周边比例** | 0.5-1.0 | 现实 |
| **chunk elapsed time gap** | 生成 → 玩家杀死有时间差，cap 不可能真瞬秒 0 | 现实 |
| **mob density cap** | (current/cap) 概率折扣 | Wiki "Mob spawning" 步骤公式 |

**最稳的 4 步折扣（实战对齐老板原话）：**

```
理论上限 × (1 - baby_rate) = 有效成年数
   × 0.4 (valid spawn 失败率中位)
   × (1 - 现实其他损耗 5-10%)
= 实际预期下限 / 中位 / 上限 三档
```

### 4. 单一上限表（数字例子）

按"100% 满 cap 立刻清零"出**理论上限**，**主动声明这是天花板**：

| 产物 | 单兔均值 | 理论上限/小时 |
|---|---|---|
| 兔肉 LIII | 2 | 3,600 |
| 兔皮 LIII | 2.5 | 4,500 |
| 兔脚（19%）| 0.19 | 342 |

老板看到这表后，**主动给中位预期（折扣后）**，**不要等老板问**。

| 折扣 | 兔肉/h | 兔皮/h | 兔脚/h |
|---|---|---|---|
| 扣 25% baby | 2,700 | 3,375 | 257 |
| × 0.4 valid spawn | **1,080** | **1,350** | **103** |

### 5. 源码证据（最少行数）

**最少 5-15 行源码 + 1-3 行 KB 引用 + changelog 0 条** = 结论硬。

---

## 反模式（7-04 同 session 3 次复发）

### ❌ 反模式 1：用 chunk 数乘期望（错算 cap）

**反例**：7-04 第 1 次答 = "289 chunks × 0.25 = 72 × 180 = 13,000 只/h"

**根因**：把 cap 当成"每个 chunk 一个 10 上限"，实际是**9×9 chunk 区域共享一个 cap = 10**。

`MobCategory.java` 注释原文：
> "The caps ... limit how many mobs of each type and category can spawn within a **9 chunk by 9 chunk square region** surrounding the chunk in which the spawn attempt is made"

**新规则**：永远先确认是哪个粒度的 cap：

| 类型 | cap 粒度 |
|---|---|
| regional 共享 cap | Monster=70 / Creature=10 / Ambient=15 |
| mob density cap | 单 chunk 内兽群密度 |
| pack spawn cap | 同群组数 |
| hostile despawn distance | 128 blocks |

### ❌ 反模式 2：不主动给折扣版 / 等老板纠错才补

**反例**：7-04 "所以总的效率是？"——老板前一题已经暗示过结论太乐观，我**仍只报理论上限 1800**。

**新规则**：每次答"理论上限"后**必须立刻跟着给中位预期**（折扣后），**不等老板再问**。

### ❌ 反模式 3：漏 baby rabbit 不掉物 + 漏 valid spawn 失败率

**反例**：7-04 没搜兔子生成规则就按 adult = 100% 算掉落——老板原话"小兔子不会有掉落物"。

**新规则**：

1. **任何 farm 产物题先 grep**：`isBaby` 在 `LivingEntity.java:574 shouldDropLoot` 一行 → **所有 baby 不掉物**
2. 还要查该 mob 的 baby spawn rate（Wiki `Spawn Egg` 表）
3. **valid spawn 失败率**默认按 0.4 中位折扣（每老板问时再校准）

### ❌ 反模式 4：套 cap=10 立刻清零 当默认假设

**反例**：7-04 默认"cap 立刻清零" = 玩家要每 20s 杀 10 只。这是**理论上限假设**，不是说现实里能跑出来。

**新规则**：先确认老板问的是"理论上限"还是"实际预期"，**未明确时假设是后者** + 主动给两档。

---

## 7-04 实战最终数字（沙漠 + 单 cap + LIII + baby 25% + valid 0.4）

| 档位 | 兔/h | 兔肉/h | 兔皮/h | 兔脚/h |
|---|---|---|---|---|
| 理论上限 | 1,800 | 3,600 | 4,500 | 342 |
| 扣 25% baby | 1,350 | 2,700 | 3,375 | 257 |
| 再 × 0.4 | 540 | 1,080 | 1,350 | 103 |

**中位预期**：约 **1000 兔肉/h** + **1300 兔皮/h** + **100 兔脚/h**。

现实里 7-04 老板布局若完美 = 接近中位。

---

## 关键自检（老板问产量题时第一动作）

```
□ source 验证：cap / cycle / mob weight 都有源码 + KB 双源
□ cap 粒度核对：是 9×9 共享还是单 chunk 还是单机？
□ baby 不掉物：搜 isBaby / shouldDropLoot（必查一次）
□ valid spawn 失败率：主动给 0.3-0.5 折扣
□ 主动给三档（上限 / 中位 / 下限）不等老板二次问
□ 标注"理论上限"vs"实际预期"区别
```

任一项打 ❌ = 落回反模式。

---

## 实战参考

- `references/cross-version-mechanism-l1-fact-2026-07-03.md` — 兄弟文件，处理"X 是否失效"类题
- `references/release-mechanics-1.21-26.2.md` — 跨版本机制改动速查
- 7-04 沙漠兔场实战 transcript（reflection 7-04 lessons）

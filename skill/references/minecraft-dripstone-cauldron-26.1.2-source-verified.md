# MC 滴水石锥 → 炼药锅 机制（dripstone cauldron farming）—— 26.1.2 源码验证

> **反编译日期**：2026-06-22
> **MC 版本**：26.1.2（patch 版，26.1 → 26.1.2 期间 dripstone 机制未改）
> **反编译器**：CFR 0.152
> **方法**：从 `server-26.1.2.jar` 提取 bundled `META-INF/versions/26.1.2/server-26.1.2.jar`，CFR 反编译关键 class

## 1. 关键常量（26.1.2 源码 `PointedDripstoneBlock.java`）

```java
private static final float DRIP_PROBABILITY_PER_ANIMATE_TICK = 0.02F;                                      // 2% (animate tick, 视觉效果)
private static final float DRIP_PROBABILITY_PER_ANIMATE_TICK_IF_UNDER_LIQUID_SOURCE = 0.12F;               // 12% (animate tick, 液体源正下方)
private static final float WATER_TRANSFER_PROBABILITY_PER_RANDOM_TICK = 0.17578125F;                       // = 45/256 ≈ 17.58%
private static final float LAVA_TRANSFER_PROBABILITY_PER_RANDOM_TICK = 0.05859375F;                        // = 15/256 ≈ 5.86%
private static final float GROWTH_PROBABILITY_PER_RANDOM_TICK = 0.011377778F;                              // = 64/5625 ≈ 1.138%
```

**两个完全独立的随机事件**：
- **animate tick 滴粒子**（视觉效果）—— 2% 或液体源正下方 12%，**不会 fill 炼药锅**
- **random tick 转移流体**（实际填桶）—— 水 17.58% / 岩浆 5.86%

⚠️ **重要区别**：`DRIP_PROBABILITY_PER_ANIMATE_TICK` 系列只生成粒子，**不填桶**。真正 fill 桶的是 random tick 触发的 `maybeTransferFluid()`。

## 2. random tick 触发频率

Java Edition `randomTickSpeed` 默认 3。每个 chunk section（16³ = 4096 方块）每 GT 中，**每个方块被选中概率 = 3/4096 ≈ 0.0732%**。

**所以一个滴水石锥每 GT 被 random tick 选中一次的概率 = 3/4096 ≈ 0.0732%**

## 3. random tick 选中后实际填桶概率

`maybeTransferFluid()` 逻辑（26.1.2 `PointedDripstoneBlock.java` L191）：

```java
public static void maybeTransferFluid(final BlockState state, final ServerLevel level, final BlockPos pos, final float randomValue) {
    if (!(randomValue > 0.17578125F) || !(randomValue > 0.05859375F)) {
        if (isStalactiteStartPos(state, level, pos)) {
            Optional<FluidInfo> fluidInfo = getFluidAboveStalactite(level, pos, state);
            if (!fluidInfo.isEmpty()) {
                Fluid fluid = fluidInfo.get().fluid;
                float transferProbability;
                if (fluid == Fluids.WATER) {
                    transferProbability = 0.17578125F;
                } else {
                    if (fluid != Fluids.LAVA) return;
                    transferProbability = 0.05859375F;
                }
                if (!(randomValue >= transferProbability)) {
                    BlockPos stalactiteTipPos = findTip(state, level, pos, 11, false);
                    if (stalactiteTipPos != null) {
                        BlockPos cauldronPos = findFillableCauldronBelowStalactiteTip(level, stalactiteTipPos, fluid);
                        if (cauldronPos != null) {
                            int fallDistance = stalactiteTipPos.getY() - cauldronPos.getY();
                            int delay = 50 + fallDistance;
                            level.scheduleTick(cauldronPos, cauldronState.getBlock(), delay);  // 50+fallDistance GT 后 fill
                        }
                    }
                }
            }
        }
    }
}
```

**条件叠加解析**：

第一个 if `!(A) || !(B)` 等价于 `randomValue ≤ 0.17578125 OR randomValue ≤ 0.05859375` = `randomValue ≤ 0.17578125`

- 水 fill：要求 `!(randomValue >= 0.17578125)` = `randomValue < 0.17578125`——因为第一个 if 已限制 ≤ 0.17578125，所以**几乎全部 randomValue 都满足**（仅 boundary 0.17578125 极端值不满足）
- **岩浆 fill：要求 `!(randomValue >= 0.05859375)` = `randomValue < 0.05859375`——约 5.86%**

## 4. 水 vs 岩浆 桶的 fill 行为差异

### 4.1 水（需要 3 次）

```java
// CauldronBlock.java receiveStalactiteDrip
if (fluid == Fluids.WATER) {
    BlockState newState = Blocks.WATER_CAULDRON.defaultBlockState();  // 直接变 water_cauldron（level 3 满）
    level.setBlockAndUpdate(pos, newState);
}
```

⚠️ **注意**：源码里 `receiveStalactiteDrip` 一步到位变成 `WATER_CAULDRON`——**不是 level 1**。所以**水桶也是 1 次填满**（不是 3 次），不像表面上的"分 3 层"理解。

**反例 / 误读**：`LayeredCauldronBlock` 的 fill 行为是分 3 层（empty → level 1 → level 2 → water_cauldron）——这是**雨**对**已部分填充的炼药锅**的 fill 行为，**不是滴水石锥的 fill 行为**。

### 4.2 岩浆（需要 1 次）

```java
if (fluid == Fluids.LAVA) {
    BlockState newState = Blocks.LAVA_CAULDRON.defaultBlockState();
    level.setBlockAndUpdate(pos, newState);
}
```

岩浆 cauldron 一次 fill 直接变 lava_cauldron（满），**岩浆和水一样都是 1 次填满**。

### 4.3 拿桶舀出

`CauldronInteractions.java` L149-153：
```java
LAVA.put(
    Items.BUCKET,
    (state, level, pos, player, hand, itemInHand) -> fillBucket(
        state, level, pos, player, hand, itemInHand, new ItemStack(Items.LAVA_BUCKET), var0x -> true, SoundEvents.BUCKET_FILL_LAVA
    )
);
```

**桶舀岩浆的前提是 cauldron 已变 lava_cauldron 状态**。

## 5. 实际每 GT 填桶概率（综合计算）

### 岩浆（单 dripstone + 单桶 + 桶正下方 + 空气柱无阻挡）

| 阶段 | 概率 | 来源 |
|------|------|------|
| 每 GT dripstone 被 random tick 选中 | 0.0732% | 3/4096 |
| 选中后 randomValue < 0.05859375 | 5.86% | 15/256 |
| isStalactiteStartPos() | 100%（构造好的话） | 条件 |
| getFluidAboveStalactite() = lava source | 100%（岩浆源正上方 2 格内） | 条件 |
| findFillableCauldronBelowStalactiteTip() 命中 | 100%（桶在 ≤ 10 格 + 空气柱） | 条件 |

**综合每 GT 一桶接到岩浆概率 = 0.0732% × 5.86% ≈ 0.00429%（4.29×10⁻⁵）**

**期望间隔 ≈ 1/0.0000429 ≈ 23,300 GT ≈ 19.4 分钟**（20 GT/sec）

**每小时成功次数 ≈ 72,000 GT × 0.00429% ≈ 3.09 次 ≈ 3 桶/小时**

### 水（同配置）

- 每 GT 概率 ≈ 0.0732% × 17.58% ≈ 0.01287%（水高于岩浆 3 倍）
- 期望间隔 ≈ 7,770 GT ≈ 6.5 分钟
- 每小时 ≈ 9.27 桶/小时

## 6. 边界条件 / 限制

### 6.1 几何条件（`findFillableCauldronBelowStalactiteTip`）

- 桶必须在滴锥尖端正下方 **≤ 10 格**
- 中间**不能有非空气方块**——例外：JE 允许**开放活板门（open trapdoor）**、**梯子**、**无碰撞箱方块**
- 桶必须**空**（empty cauldron），不能已经 fill 过

### 6.2 滴锥必须是 stalactite 起始位置

- TIP_DIRECTION 向下（stalactite 形，不是 stalagmite 向上）
- 必须是从 tip 往顶部沿 dripstone 链找到的第一个块（`isStalactiteStartPos`）

### 6.3 流体源在尖端正上方 2 格内

- **水**：waterlogged block 或 water source
- **岩浆**：lava source
- 必须是 source 形态，**流动形态无效**

### 6.4 滴锥高度限制

- < 11 blocks 才能正常 fill（`MAX_SEARCH_LENGTH_WHEN_CHECKING_DRIP_TYPE = 11`）

## 7. 1.21+ 跨版本常量对比

| 版本 | `LAVA_TRANSFER_PROBABILITY_PER_RANDOM_TICK` | 备注 |
|------|-------------------------------------------|------|
| 1.21.1 | 0.05859375F | 引入 dripstone → cauldron（1.17+）后稳定 |
| 26.1.2 | 0.05859375F | **未改** |
| 26.2-rc-1 | 0.05859375F | **未改**（推测，需 -rc-1 源码验证） |

**机制稳定**，从 1.17 dripstone 加入至今数字没变过。

## 8. 实战建议（农场设计）

### 8.1 单 dripstone 单桶

- 岩浆：**~3 桶/小时**
- 水：**~9 桶/小时**
- 适用：单机/小规模

### 8.2 多 dripstone 阵列

- 每个 dripstone 间隔 **≥ 11 格**（避免滴锥高度互相干扰）
- 每个 dripstone 独立配桶
- 阵列 N 个 dripstone：**N × 3 桶岩浆/小时**（理论上限）

### 8.3 必踩的坑

- **桶必须正下方**——偏一格都不 fill
- **岩浆源不是流动岩浆**——必须 source 形态
- **dripstone 高度 < 11 blocks**——超长无效
- **桶不能被部分 fill**——已经 water_cauldron 不会继续 fill（会发出"already filled"事件）
- **拿空桶才能舀 lava**——满 lava bucket 不会进 lava cauldron

## 9. 关键文件位置（26.1.2 源码）

```
~/桌面/MinecraftFile/src_26.1.2/net/minecraft/world/level/block/
├── PointedDripstoneBlock.java          (核心逻辑, L57-58 常量, L191 maybeTransferFluid)
├── CauldronBlock.java                  (L60-78 receiveStalactiteDrip)
├── AbstractCauldronBlock.java          (基础类)
├── LavaCauldronBlock.java              (lava cauldron 状态)
└── ../../../core/cauldron/
    ├── CauldronInteractions.java       (L149-153 桶舀岩浆)
    └── CauldronInteraction.java        (接口)
```

## 10. 适用版本

- 1.17+ 引入 dripstone → cauldron 机制
- 1.21.1 / 26.1.2 / 26.2（推测）常量值 `0.05859375F` 未改
- 26.1.2 = patch 版，与 26.1 之间 dripstone 机制无 API 差异

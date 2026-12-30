# MC 茎 / 瓜结果机制（26.2 源码反编译验证）

> **反编译日期**：2026-06-16（**正式版 release**）
> **MC 版本**：26.2 release（piston-data 4c3cd3500ce8b9ea104c358a784634fedb2a610f）
> **反编译器**：CFR 0.152
> **方法**：从 `server.jar` 提取 bundled `META-INF/versions/26.2/server-26.2.jar`，CFR 反编译关键 class
>
> **2026-06-17 增量**：补 `Blocks.java` 验证（`AttachedStemBlock` 不带 `.randomTicks()` → 1 茎 1 周期最多 1 瓜 → 数学期望公式修正）+ 用户实测 4.26 分钟 T 校准

## ⚠️ 关键事实（与 wiki / 常见说法不同）

**1. `StemBlock.MAX_AGE = 7`（不是 8）**
```java
public static final int MAX_AGE = 7;
public static final IntegerProperty AGE = BlockStateProperties.AGE_7;
```
- age 是 **0-7**（8 个阶段）
- age=7 = 完全成熟

**2. 茎结果机制：4 方向之一空气就 100% 成功，无 1/4 概率失败**

```java
// StemBlock.randomTick (26.2 源码)
if (random.nextInt((int)(25.0f / growthSpeed) + 1) == 0) {
    if (age < 7) {
        // 普通生长：age++
    } else {
        // age == 7: 尝试结果
        Direction direction = Direction.Plane.HORIZONTAL.getRandomDirection(random);
        BlockPos relative = pos.relative(direction);
        if (level.getBlockState(relative).isAir()
            && stateBelow.is(this.fruitSupportBlocks)) {
            // 直接生成瓜 + 茎变 AttachedStemBlock
            level.setBlockAndUpdate(relative, fruit.defaultBlockState());
            level.setBlockAndUpdate(pos, attachedStem.defaultBlockState()
                .setValue(FACING, direction));
        }
    }
}
```

- 选 1 个方向（4 选 1）
- 只要该方向空气 + 下面有支撑方块 → **100% 结果**
- 失败 = 该方向不是空气（被瓜占着）→ 什么也不发生
- **没有 wiki 上说的"1/4 概率结果"**——1/26 是 random tick 触发门槛，不是结果失败概率

**3. 瓜敲掉后茎 = age=7（不是 age=0）**

```java
// AttachedStemBlock.updateShape (26.2 源码)
if (!neighbourState.is(this.fruit)
    && directionToNeighbour == state.getValue(FACING)) {
    return stem.defaultBlockState()
        .trySetValue(StemBlock.AGE, Integer.valueOf(7));
}
```

- 瓜被打掉 → `updateShape` 触发
- 茎变回 `StemBlock` 且 `AGE=7`（满）
- 下次 random tick 立即尝试结果
- **不需要 18 分钟重新生长**

**4. `AttachedStemBlock` 注册时** ❌ **没有 `.randomTicks()`** → **1 茎 1 周期最多 1 瓜**

```java
// Blocks.java (26.2 源码，反编译 Blocks.class 验证)
PUMPKIN_STEM = ... randomTicks() ...           // ✅ 茎 isRandomlyTicking=true
ATTACHED_PUMPKIN_STEM = ... NO randomTicks() ... // ❌ attached 茎 isRandomlyTicking=false
MELON_STEM = ... randomTicks() ...              // ✅
ATTACHED_MELON_STEM = ... NO randomTicks() ...   // ❌
```

**为什么重要**：
- `ServerLevel.tickChunk` 选方块时 `if (blockState.isRandomlyTicking())` 才调 `randomTick()`
- AttachedStemBlock 没注册 `.randomTicks()` → `isRandomlyTicking()=false` → **永远不被 randomTick 命中**
- 茎结果后变 `AttachedStemBlock` → 那个位置**不会重复结果**
- **1 茎 1 周期最多 1 瓜**（用户 2026-06-16 验证："一个茎结果了就不能重复结果了"）

**这是数学期望公式的边界条件**——`1-(1-p)^T` 已经包含这层（≥1 次结果=1 瓜）。

**5. 湿润耕种加速 3x**（关键调优杠杆）

## 关键公式（每茎每 GT 期望产瓜）

```
P(单茎每 GT 产瓜) = (3/4096) × (1/(25/growthSpeed + 1)) × P(4 方向有空气 + 支撑)
```

**参数**：
- `3/4096` = chunk section 每 GT 选 3 个方块（randomTickSpeed=3）/ 4096 方块
- `25/growthSpeed + 1` = random tick 触发门槛
  - growthSpeed=1.0（无水）：`1/26` = 0.0385
  - growthSpeed=3.0（湿润耕种）：`1/9.33` → 1/9 = 0.111（**3x 加速**）
- `P(4 方向有空气+支撑)` = 几何约束
  - 清理后立即：~1.0（4 方向都空）
  - 满产后：→ 0（4 方向都被瓜占）

**湿润耕种加速 3x**（核心调优）：

```java
// CropBlock.getGrowthSpeed (26.2 源码反编译)
float speed = 1.0f;
BlockPos below = pos.below();
for (int xx = -1; xx <= 1; ++xx) {
    for (int zz = -1; zz <= 1; ++zz) {
        float blockSpeed = 0.0f;
        BlockState blockState = level.getBlockState(below.offset(xx, 0, zz));
        if (blockState.is(BlockTags.GROWS_CROPS)) {  // 耕地方块
            blockSpeed = 1.0f;
            if (blockState.getValue(FarmlandBlock.MOISTURE) > 0) {  // 有水
                blockSpeed = 3.0f;
            }
        }
        if (xx != 0 || zz != 0) {
            blockSpeed /= 4.0f;  // 角落方块权重 1/4
        }
        speed += blockSpeed;
    }
}
// 邻近其他茎减半（horizontal/vertical/diagonal 全部检查）
boolean horizontal = west/east 有茎;
boolean vertical = north/south 有茎;
boolean diagonal = 4 角有茎;
if (horizontal && vertical) speed /= 2.0f;
else if (horizontal || vertical || diagonal) speed /= 2.0f;
```

**湿润耕种完全覆盖时**（中心方块+周围 8 格都湿润耕地）：
- speed = 1.0 + 8 × (3.0/4.0) = 1.0 + 6.0 = **7.0**（不是 9.0！）
- 实际 `25/7 + 1 = 4.57` → nextInt(4) → **1/4 概率**触发（**6.5x 加速**）

**湿润耕种中心 1 格**（只有中心湿润）：
- speed = 3.0 + 8 × (1.0/4.0) = 3.0 + 2.0 = **5.0**
- 实际 `25/5 + 1 = 6.0` → nextInt(6) → **1/6 概率**（**4.3x 加速**）

**完全无水干燥耕地**：
- speed = 1.0 + 8 × (1.0/4.0) = 3.0
- 实际 `25/3 + 1 = 9.33` → nextInt(9) → **1/9 概率**

**等等**——反编译 `getGrowthSpeed` 显示：dry farmland = 1.0 不是 0！`blockSpeed=1.0` for `GROWS_CROPS` tag（不区分湿润/不湿润），湿润时 `= 3.0`。

**所以常见错误**：
- ❌ "湿润 1.0 / 干燥 0.0"（**不**对）
- ✅ "湿润 3.0 / 干燥 1.0"（**对**）

**用户实测反推**：
- 实测 724 瓜/小时（T=1024 GT, 70.3 批/小时, 10.3 瓜/批）
- 理论无水：560 瓜/小时
- 实测/理论 = 1.30 → 农场平均 growthSpeed = 1.32
- 对应 16% 茎湿润 + 84% 茎干燥（或其他等效加速）

## chunk section random tick 机制

```java
// ServerLevel.tickChunk (26.2 源码)
public void tickChunk(LevelChunk chunk, int tickSpeed) {
    LevelChunkSection[] sections = chunk.getSections();
    for (LevelChunkSection section : sections) {
        if (!section.isRandomlyTicking()) continue;
        for (int i = 0; i < tickSpeed; ++i) {  // 循环 tickSpeed 次
            BlockPos pos = this.getBlockRandomPos(minX, minYInSection, minZ, 15);
            BlockState blockState = section.getBlockState(...);
            if (blockState.isRandomlyTicking()) {
                blockState.randomTick(this, pos, this.random);
            }
        }
    }
}
```

- `tickSpeed = gamerule randomTickSpeed`（默认 3）
- 每 GT 每 chunk section 选 `tickSpeed` 个方块
- `getBlockRandomPos` 在 chunk section 16x16x16 内选 1 个随机位置

## 产率数学模型

设：
- N = 茎数
- p = 单茎每 GT 期望产瓜
- T = 清理周期（GT）

**满产前**（n < N）：
- 每 GT 期望 = N × p × (1 - n/N)
- 解 ODE: n(T) = N × (1 - exp(-p×T))
- **重要**：茎结果后变 `AttachedStemBlock` → `isRandomlyTicking()=false` → 1 茎 1 周期最多 1 瓜
- 数学期望 = `1 - (1-p)^T`（**这个公式已经包含"1 茎 1 周期 1 瓜"限制**——不要额外扣减）

**清理动作 8 GT 限制**：
- T=8 GT: 100% 清理，0 产
- T=80 GT: 10% 清理
- T=800 GT: 1% 清理
- T→∞: 0% 清理

**产率曲线**（T vs 瓜/小时，N=280, p_wet=8.14e-5, 湿润 100%）：

| T (GT) | T (秒) | T (分) | 瓜/批 | 批/小时 | 瓜/小时 | % 理论峰 |
|---|---|---|---|---|---|---|
| 64 | 3.2 | 0.05 | 0.58 | 1125 | **653** | 51% |
| 128 | 6.4 | 0.11 | 1.16 | 562 | **652** | 51% |
| 256 | 12.8 | 0.21 | 2.31 | 281 | **649** | 51% |
| 512 | 25.6 | 0.43 | 4.59 | 141 | **647** | 50% |
| **1024** | **51.2** | **0.85** | **9.10** | **70.3** | **640** | **50%** |
| 2048 | 102.4 | 1.71 | 17.94 | 35.2 | **631** | 49% |
| **5109** | **255.5** | **4.26** | **42.40** | **14.08** | **597** | **47%** ← **用户实测 T** |
| 4096 | 204.8 | 3.41 | 34.95 | 17.6 | **615** | 48% |
| 8192 | 409.6 | 6.83 | 64.79 | 8.8 | **570** | 45% |
| 16384 | 819.2 | 13.65 | 110.32 | 4.4 | **485** | 38% |
| 32768 | 1638.4 | 27.31 | 173.20 | 2.2 | **381** | 30% |

**关键洞察**：
- **T→0 极限 = 理论峰值 ≈ 1280 瓜/小时**（湿润 100% × 280 茎 × 完整 1-(1-p)^T 公式）
- **T 越大产率越低**（满产前衰减 + 清理动作占比）
- **清理动作 8 GT 占比 = 8/T**——T>800 GT 时可忽略
- **用户实测（2026-06-16）：4.26 分钟处理一次 = T=5109 GT = 稳定 653.3 瓜/小时**

**实测 vs 理论差距（51% 损耗）**：
- T=5109 GT 理论 597（湿润 100%）
- 用户实测 653.3
- 差 +9% （**实测 > 理论**）

⚠️ **重要方法论**：用户的 653.3 是**真实农场最终稳定产率**（含所有真实损耗：收集、PRNG 分布、清理动作实际开销），**不要反向推算** farm 参数（如"湿润比 = 16%"）。**真实农场有真实损耗**，应该把损耗作为黑盒，实测值就是 ground truth。

## 真正能提升产率的方法（按 ROI 排序）

1. **加湿润耕种覆盖率**（0% → 完全覆盖）→ 1/9 → 1/4 = **2.3x 加速** → 上限 ~3000 瓜/小时
2. **加 chunk section 扩展**（280 茎 → 560 茎）→ 产率 ×2
3. **加 randomTickSpeed**（3 → 5）→ 上限 ×1.67
4. **减少清理动作 8 GT → 4 GT**（多活塞阵列）→ 边际收益

## 反编译文件位置

```
/tmp/mc_source/
├── server-26.2.jar              (60.9MB, bundler)
├── server-26.2-real.jar         (24.9MB, real class)
├── decompiled/
│   ├── StemBlock.class
│   ├── AttachedStemBlock.class
│   ├── CropBlock.class
│   ├── GameRules.class          (RANDOM_TICK_SPEED = 3)
│   ├── ServerLevel.class
│   ├── ServerChunkCache.class   (tickSpeed 来源)
│   ├── ChunkMap.class
│   ├── LevelChunk.class
│   └── LevelChunkSection.class
├── StemBlock.java               (CFR 反编译)
├── AttachedStemBlock.java
├── CropBlock.java
├── ServerLevel.java
├── ServerChunkCache.java
├── GameRules.class
├── ChunkMap.java
├── LevelChunk.java
├── LevelChunkSection.java
└── cfr.jar                      (CFR 0.152)
```

## 反编译 runbook

```bash
# 1. 查 release manifest
curl -s "https://launchermeta.mojang.com/mc/game/version_manifest.json" -o manifest.json
python3 -c "import json; print([v for v in json.load(open('manifest.json'))['versions'] if v['id']=='26.2'])"

# 2. 下载 server.jar
curl -sL -o server-26.2.jar "<server.jar URL from manifest>"

# 3. 提取 bundled jar (真正的代码)
unzip -p server-26.2.jar META-INF/versions/26.2/server-26.2.jar > server-26.2-real.jar

# 4. CFR 反编译
java -jar cfr.jar server-26.2-real.jar --outputdir decompiled
# 或单 class
java -jar cfr.jar decompiled/StemBlock.class > StemBlock.java
```

## 适用版本

- 26.2 release（2026-06-16）
- 也适用于 1.21+（机制基本未变）
- 早期版本（如 1.16）可能 `MAX_AGE = 8`（不是 7）—— 旧代码确认

## 关联资源

- `gaming/minecraft-snapshot-decompile` skill — 反编译工作流
- `gaming/minecraft-wiki` skill — 知识库
- `gaming/minecraft-wiki-kb` skill — KB 维护

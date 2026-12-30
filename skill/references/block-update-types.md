# Block Update 四种类型 + BUD/Observer/比较器 兼容性

> 来源：6-14 用户 L3 红石题沉淀（探测铁轨 + comparator update + BUD/Observer/比较器响应差异）
> 适用范围：MC 1.21+ / 26.x 全部版本（机制跨版本稳定）

## 1. 4 种 block update 类型

来源 `Block update.txt` L17-25 优先级表 + `Level.setBlock()` L246-257 源码：

| Priority | 名称 | 范围 | 接收方 | 触发源码方法 |
|---|---|---|---|---|
| 0 | **NC**（Neighbor Changed / 红石更新） | 6 邻居（西/东/下/上/北/南） | 所有方块 | `Level.updateNeighborsAt()` |
| **1** | **comparator update**（Block entity update / Update neighbor for output signal） | **4 水平方向**（北/东/南/西），**含隔 1 格红石导体** | **只发给比较器** | `Level.updateNeighbourForOutputSignal()` |
| 2 | **PP**（Post Placement / update shape） | 6 邻居 `updateShape` | 形态相关方块 | `Block.updateNeighbourShapes()` |
| 3 | scheduled tick priority | — | scheduled tick 优先级（不与上面 3 种混用） | — |

**comparator update 是 1.5（13w05a）后新增的、独立于 NC/PP 的第 3 种 block update**——`Block update.txt:456-467` 有完整定义。

## 2. comparator update 的源码路径

`Level.updateNeighbourForOutputSignal()` 源码（`Level.java:777-789`）：

```java
public void updateNeighbourForOutputSignal(BlockPos pos, Block changedBlock) {
    for (Direction direction : Direction.Plane.HORIZONTAL) {  // 4 水平方向
        BlockPos relativePos = pos.relative(direction);
        BlockState state = this.getBlockState(relativePos);
        if (state.is(Blocks.COMPARATOR)) {
            this.neighborChanged(state, relativePos, changedBlock, null, false);  // 水平 1 格
            continue;
        }
        if (!state.isRedstoneConductor(this, relativePos) ||
            !(state = this.getBlockState(relativePos = relativePos.relative(direction))).is(Blocks.COMPARATOR)) continue;
        this.neighborChanged(state, relativePos, changedBlock, null, false);  // 隔 1 格
    }
}
```

**关键 3 条**：
1. **只扫水平 4 方向**（`Direction.Plane.HORIZONTAL` = 北/东/南/西，**不**含上和下）
2. **只发给比较器**（`state.is(Blocks.COMPARATOR)` 过滤）
3. **含隔 1 格红石导体**（`state.isRedstoneConductor` 之后再看 `relativePos.relative(direction)`）

## 3. comparator update 的发送条件

`Level.setBlock()` 源码（`Level.java:246-251`）：

```java
if ((updateFlags & 1) != 0) {  // UPDATE_NEIGHBORS flag
    this.updateNeighborsAt(pos, oldState.getBlock());  // 6 邻居 NC
    if (!this.isClientSide() && blockState.hasAnalogOutputSignal()) {
        this.updateNeighbourForOutputSignal(pos, block);  // comparator update
    }
}
```

**关键**：`blockState.hasAnalogOutputSignal()` 必须为 `true`——只有声明了"输出模拟信号"的方块（探测铁轨/漏斗/炼药锅/展示框/红石灯等）才发。

**Wiki 原文 `Block update.txt:464` 补充**：
> "Comparators can also read some entities (item frames and glow item frames), as such, these entities can send comparator updates too, even though they are not blocks."

**实体也能发 comparator update**（`ItemFrame.java:294` / `ItemFrame.java:333`）——**只发给比较器**。

## 4. NC 是 1 层不 DFS（关键认知纠正）

`NeighborUpdater.updateNeighborsAtExceptFromFacing()` 源码（`NeighborUpdater.java:33-38`）：

```java
default public void updateNeighborsAtExceptFromFacing(BlockPos pos, Block block, @Nullable Direction skipDirection, @Nullable Orientation orientation) {
    for (Direction direction : UPDATE_ORDER) {  // 西/东/下/上/北/南
        if (direction == skipDirection) continue;
        this.neighborChanged(pos.relative(direction), block, null);  // 只发 1 层
    }
}
```

**关键**：`BlockBehaviour.handleNeighborChanged()`（L1059-1061）只调方块自己的 `neighborChanged()`——**不递归**——**普通方块默认不重写 `neighborChanged` 不转发**——**NC 链只走 1 层**。

**BUD 装置的红石粉/红石块必须在 6 邻居内**——**隔 1 格就 BUD 检不到**。

## 5. 3 种 update 的接收方行为对照

| 接收方 | NC（priority 0） | comparator update（priority 1） | PP（priority 2） |
|---|---|---|---|
| **红石粉** | ✅ 立即响应 `getSignal` 重算 → 状态变 | ❌ 红石粉不在 comparator update 名单 | ✅ `updateShape` 重算形态 |
| **BUD 装置**（红石粉+红石块+活塞） | ✅ 检到红石粉状态变 → 活塞 QC 触发 | ❌ **BUD 检不到 comparator update 的根因** | ✅ BUD 主要检 PP |
| **Observer（侦测器）** | ✅ 状态变化触发 | ❌ Observer 收 comparator update 无变化 | ✅ `updateShape` 触发 schedule |
| **比较器** | ✅ `DiodeBlock.neighborChanged` 调 `checkTickOnNeighbor` schedule 2gt 重算 | ✅ **比较器是唯一直接接收方**——`DiodeBlock.neighborChanged` 同路径 schedule 2gt 重算 | ✅ `updateShape` 调（但比较器 `updateShape` 默认不响应状态） |
| **红石中继器** | ✅ 状态锁存/解锁检查 | ❌ 不收 | ❌ 不收 |

**关键差异**：
- **红石粉响应 NC 立即**（state 改变）
- **比较器响应任何 update 都 schedule 2gt 后**才 tick 重算（`DiodeBlock.checkTickOnNeighbor` L165-168）
- **BUD 装置完全无法收 comparator update**——因为红石粉/红石块/活塞都不在名单里

## 6. 探测铁轨 + 实体进入 = 3 套 update 完整路径

`DetectorRailBlock.java:67-75` `entityInside()`：

```java
protected void entityInside(BlockState state, Level level, BlockPos pos, Entity entity, ...) {
    if (level.isClientSide()) return;
    if (state.getValue(POWERED).booleanValue()) return;  // 已通电不重检
    this.checkPressed(level, pos, state);
}
```

**`checkPressed()` L93-124 关键 3 段**：

```java
if (shouldBePressed && !wasPressed) {  // 矿车进入（POWERED 翻 true）
    level.setBlock(pos, newState, 3);  // flag 3 = UPDATE_NEIGHBORS + UPDATE_CLIENTS
    // ↑ setBlock L247 走 6 邻居 NC + L249 走 4 水平 comparator update（如果 hasAnalogOutputSignal）
    // ↑ setBlock L255-256 走 6 邻居 PP
    level.updateNeighborsAt(pos, this);                              // 显式发 NC 6 邻居
    level.updateNeighborsAt(pos.below(), this);                      // 显式发 NC 给下方
    level.setBlocksDirty(pos, state, newState);
}
if (!shouldBePressed && wasPressed) { /* 矿车离开，同上 */ }
if (shouldBePressed) {
    level.scheduleTick(pos, this, 20);  // POWERED=true 时 schedule 20gt 后续检测
}
level.updateNeighbourForOutputSignal(pos, this);  // ★★★ 无条件发 comparator update（在 if 外）
```

**关键观察**：
- L123 `updateNeighbourForOutputSignal()` 写在了 POWERED 翻转的两个 if 外面——**任意实体（玩家/掉落物/生物/矿车）进入**都执行
- L100 `getInteractingMinecartOfType()` 只查矿车——**非矿车实体**让 `shouldBePressed=false`——**POWERED 不翻转**——**L106 / L114 的 if 都不进**——**没有 NC 也没有 PP**——**但 L123 仍执行**——**只有 comparator update 发出**

**实体类型 × 发什么 update 完整对照表**：

| 实体 | POWERED 翻不翻 | NC | PP | comparator update |
|---|---|---|---|---|
| 矿车进入 | false → true | ✅ L247 + L108 显式 | ✅ L255-256 | ✅ L249 + L123 |
| 矿车离开 | true → false | ✅ L114 显式 | ✅ L255-256 | ✅ L114 隐式 + L123 |
| **非矿车实体**（玩家/掉落物/生物） | **不变** | ❌ | ❌ | ✅ **只 L123** |
| POWERED=true 时再踩 | — | ❌（L71 直接 return，不走 checkPressed） | ❌ | ❌ |

**最后一行是关键边界**：POWERED=true 时任意实体进入，L71 直接 return，**不发任何 update**——**包括 comparator update**。

## 7. 比较器刷新 = 缓存的 `getAnalogOutputSignal` 值

`ComparatorBlock`（继承 `DiodeBlock`）缓存输入位置 `getAnalogOutputSignal`：

- 任何 update 让 `DiodeBlock.neighborChanged()` L83 触发 → `checkTickOnNeighbor` L152 → `calculateOutputSignal` L172 重读
- 重读时 `ComparatorBlock.getInputSignal()` L110-127 读 target 位置方块的 `getAnalogOutputSignal`
- 缓存值对比 → 变化就 `level.scheduleTick(pos, this, 2, priority)` L167

**典型现象解释**：

1. **炼药锅有水 → 比较器亮**（炼药锅有 `getAnalogOutputSignal`）
2. **活塞抽走炼药锅** → 炼药锅变空气 → **空气 `hasAnalogOutputSignal=false` 不发 comparator update**（`Level.setBlock` L249 条件不满足）→ **比较器缓存旧值** → **还亮着**（"BUD 状态"）
3. **非矿车实体走过探测铁轨**（探测铁轨在比较器水平 4 方向 1 格）→ 探测铁轨 L123 发 comparator update → 比较器 `checkTickOnNeighbor` → 重读输入位置（炼药锅已被抽走 = 空气 = 0）→ 缓存值变 0 → schedule 2gt → 熄灭

**这就是"探测铁轨发的更新能改比较器状态但 BUD/Observer 检不到"的根因**——comparator update 是 BUD/Observer 完全无法接收的更新通道。

## 8. BUD 在 1.21+ 红石里的现状

**BUD 装置的原理**（`Piston.txt` L91-102 `quasi-connectivity` + 经典 BUD）：

```
[红石粉][红石块]  →  活塞 QC
```

- 红石粉接收 NC → `getSignal` 重算 → 状态变 → 充能/去充能红石块 → 活塞 QC 触发
- **BUD 检的是"红石粉状态变"**——**红石粉响应 NC**——**不响应 comparator update**（不在名单）

**BUD 检不到的 3 种 update**：
1. **comparator update**（priority 1）——红石粉不收
2. **scheduled tick**（priority 3）——不走 `updateNeighborsAt` 路径
3. **自身方块 update**（priority -3 / -2）——`onPlace` / `onRemove` 自更新

**BUD 能检的 update**：NC（红石粉状态变）+ PP（红石粉形态变）——**这两种是 BUD 唯一能检的**。

## 9. 答题模板（L3 红石题专用）

回答 L3 红石机制题时按这个结构：

### 1. wiki 原文 + L1 fact
- 引用 `Block update.txt` 优先级表 + `Block update.txt:456-467` comparator update 定义
- 讲清 4 种 update 类型的差异

### 2. 数字例子 + 场景
- 探测铁轨 POWERED 翻转时发 3 套 update
- 非矿车实体进入时只发 comparator update
- 炼药锅被抽走时不发 comparator update（空气不发）

### 3. 源码验证（3-8 行）
- `Level.updateNeighbourForOutputSignal()` L777-789 完整 12 行（这是核心）
- `DetectorRailBlock.checkPressed()` L93-124 关键 L106/L114/L123 3 段
- `Level.setBlock()` L246-251 comparator update 触发条件
- `NeighborUpdater.updateNeighborsAtExceptFromFacing()` L33-38 证明 NC 只走 1 层

### 4. 现象解释
- 列出"BUD 检不到" + "比较器刷新" + "缓存旧值" 这 3 个对应关系
- 解释"comparator update 绕过红石粉直接给比较器"的本质

### 末段（可选）
- 跨 3 个版本（1.21.1 / 26.1.2 / 26.2-rc-1）源码一致——1 句

**答完之后停**——不补"应用场景"。

## 10. 已知坑

- **别把 comparator update 等同于 NC**——它们是优先级 0 vs 1 的两套独立通道
- **别假设 NC DFS 链**——NC 只走 1 层（6 邻居 + 不递归）——BUD 装置必须放在 6 邻居内
- **别忽略 L123 在 if 外**——这是"非矿车实体进入发 comparator update"的根因
- **别写"所有方块状态变化 BUD 都能检"**——BUD 只能检 NC/PP，检不到 comparator update 和 scheduled tick
- **别把"实体碰到探测铁轨"说成"探测铁轨 POWERED 翻转"**——非矿车实体进入时 POWERED 不变，只发 comparator update
- **Wiki 原文 `Block update.txt:464`**：comparator update **含隔 1 格红石导体**——别写成"必须直接相邻"

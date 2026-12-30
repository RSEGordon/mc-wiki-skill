# 探测铁轨 + 比较器 + BUD + Observer 实战装置总结

> 整理时间：2026-06-14
> 更新：2026-06-14（新增第 10 节：矿车 vs 非矿车触发频率差异）

---

## 10. 矿车 vs 非矿车：两套触发机制对比（2026-06-14 新发现）

### 源码证据

**非矿车实体：每 tick 通过 `entityInside()` 触发**

```java
// Entity.java L916-973 — baseTick() 每 tick 跑
protected void applyEffectsFromBlocks() {
    this.finalMovementsThisTick.clear();
    this.finalMovementsThisTick.addAll(this.movementThisTick);
    if (this.finalMovementsThisTick.isEmpty()) {
        // 没移动也加一格（from=to），确保静止实体也能触发
        this.finalMovementsThisTick.add(new Movement(this.oldPosition(), this.position()));
    } else if (this.finalMovementsThisTick.getLast().to.distanceToSqr(this.position()) > 9.99E-11) {
        // 额外追加最终位置段
        this.finalMovementsThisTick.add(new Movement(this.finalMovementsThisTick.getLast().to, this.position()));
    }
    this.applyEffectsFromBlocks(this.finalMovementsThisTick);  // ← 关键
}

// Entity.java L1271-1303 — checkInsideBlocks() 对每段路径检测
private int checkInsideBlocks(Vec3 from, Vec3 to, ...) {
    BlockGetter.forEachBlockIntersectedBetween(from, to, ... (blockIntersection, iteration) -> {
        BlockState state = this.level().getBlockState(blockIntersection);
        boolean insideBlock = ...;
        if (insideBlock) {
            state.entityInside(this.level(), blockIntersection, this, ...);  // ← 每 tick
            this.onInsideBlock(state);
        }
        return true;
    });
}

// DetectorRailBlock.java L67-75 — entityInside() 响应
protected void entityInside(BlockState state, Level level, BlockPos pos,
                            Entity entity, ...) {
    if (level.isClientSide()) return;
    if (state.getValue(POWERED)) return;   // ★ POWERED=true 时直接 return
    this.checkPressed(level, pos, state);    // POWERED=false 时才调 checkPressed
}
```

**矿车实体：通过 `tick()` + `scheduleTick(20gt)` 触发**

```java
// DetectorRailBlock.java L78-83 — tick() 被计划刻触发
protected void tick(BlockState state, ServerLevel level, BlockPos pos, RandomSource random) {
    if (!state.getValue(POWERED)) return;   // POWERED=false → 直接返回
    this.checkPressed(level, pos, state);   // POWERED=true → 调 checkPressed
}

// DetectorRailBlock.java L120-123 — checkPressed() 内
if (shouldBePressed) {                     // 有矿车
    level.scheduleTick(pos, this, 20);      // 再注册一个 20gt 后的 tick（自循环）
}
level.updateNeighbourForOutputSignal(pos, this);  // 无条件发 comparator update
```

### 完整行为矩阵

| 实体类型 | POWERED 状态 | 触发方式 | 频率 | 触发什么 |
|---|---|---|---|---|
| **非矿车** | POWERED=false | `entityInside()` 每 tick | **每 tick 1 次** | `checkPressed()` → 有无矿车 → POWERED 翻 true / 不变 → scheduleTick / comparator update |
| **非矿车** | POWERED=true | `entityInside()` 每 tick | **每 tick 1 次** | **直接 return**（L71）→ 什么都不做 |
| **矿车** | POWERED=true | `tick()` + `scheduleTick(20)` | **每 20gt 1 次** | `checkPressed()` → 重新检测矿车仍在 → scheduleTick(20) 自循环 + comparator update |
| **矿车** | 矿车刚进入 | `entityInside()` | 一次性 | `checkPressed()` → POWERED false→true → scheduleTick(20) + 3 套更新全发 |
| **矿车** | 矿车刚离开 | `tick()` | 一次性 | `checkPressed()` → POWERED true→false → 3 套更新全发 |

### 关键设计意图

1. **`entityInside()` L71 的 `if (POWERED) return`**：POWERED=true 时玩家/生物走过不触发任何操作——因为 POWERED=true 时矿车已经把铁轨"压着"了，不需要重复检测
2. **`scheduleTick(20)` 自循环**：矿车是实体，铁轨无法通过 `entityInside()` 持续检测（矿车在 tick() 里移动，不走 `checkInsideBlocks` 路径）——所以用 `scheduleTick` 轮询矿车是否还在
3. **L123 在 if 外**：comparator update 是独立于 POWERED 翻转的事件通知——矿车一直在期间每次 tick 也会发

### 频率结论

- **玩家/生物走路**：每 tick 1 次（`entityInside()`）
- **矿车在铁轨上**：每 20gt 1 次（`tick()` + `scheduleTick(20)` 自循环）
- 两者频率在时间上几乎相同（约 1 秒 1 次），但路径完全不同——非矿车靠每 tick 移动检测，矿车靠计划刻轮询


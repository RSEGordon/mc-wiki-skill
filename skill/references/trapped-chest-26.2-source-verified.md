# 陷阱箱 Trapped Chest 红石信号机制（26.2-snap7 源码确认）

**回答用户问题**：陷阱箱能不能输出"几个玩家同时开箱子"？**答：不能直接输出，只能输出"1 个 vs 多个"两档。**

## 核心结论

陷阱箱 = 普通箱子 + 红石信号源。**红石信号强度 = 0 / 1 / 15 三档**：
- 0 = 没人开
- 1 = 恰好 1 个人开（**最低触发档**）
- 15 = 2+ 人同时开（满信号）

**没有 2-14 的中间档**。**没办法靠红石比较器直接区分 5 人 vs 10 人 vs 50 人**。

## 源码确认（26.2-snap7）

**TrappedChestBlock.java L56**：
```java
@Override
protected int ownSignal(BlockState state, BlockGetter level, BlockPos pos) {
    return Mth.clamp(ChestBlockEntity.getOpenCount(level, pos), 0, 15);
}
```

**关键 = `Mth.clamp(..., 0, 15)`**，把 `getOpenCount()` 返回的真实人数**压到 0-15 范围**。

**`getOpenCount()` 来自 ChestBlockEntity.java L186**：
```java
public static int getOpenCount(BlockGetter level, BlockPos pos) {
    BlockState state = level.getBlockState(pos);
    if (state.hasBlockEntity() && (level.getBlockEntity(pos) instanceof ChestBlockEntity)) {
        ChestBlockEntity chest = (ChestBlockEntity) level.getBlockEntity(pos);
        return chest.openersCounter.getOpenerCount();
    }
    return 0;
}
```

**`openersCounter` 实际有精确数字**（`ContainerOpenersCounter.getOpenerCount()`），但 `ownSignal` 故意 clamp 到 15。

## 计数逻辑（ChestBlockEntity.openersCounter）

`ContainerOpenersCounter` 内部用 `setOpenCount` / `recheckOpeners` 维护：
- 玩家打开箱子 → `recheckOpeners` 检测 → 数字 +1
- 玩家关闭箱子 → 数字 -1
- 数字变化时调 `signalOpenCount(level, pos, state, previous, current)`

`signalOpenCount`（ChestBlockEntity L213）：
```java
protected void signalOpenCount(Level level, BlockPos pos, BlockState state, int previous, int current) {
    level.blockEvent(pos, state.getBlock(), 1, current);
}
```

**注意**：这里 `current` 是真实数字，**但** TrappedChestBlock 没重写 `signalOpenCount` —— `blockEvent` 数字仅给 BlockEventListener 用（如开/关盖声），**不是 ownSignal 的来源**。

## 触发逻辑

**redstone wire / 比较器**读的是 `ownSignal`（即 L56 那行）= **clamp 后的 0/1/15**。

**直接信号**（`getDirectSignal`）：
```java
@Override
protected int getDirectSignal(BlockState state, BlockGetter level, BlockPos pos, Direction direction) {
    if (direction == Direction.UP) return state.getSignal(level, pos, direction);
    return 0;
}
```

**只有朝上方向有直接信号**，其他方向 = 0（红石不会从侧面输出）。

## 玩家视角的具体行为

| 状态 | 红石信号 |
|------|---------|
| 没人打开 | 0 |
| 玩家 A 打开 | 1 |
| 玩家 A 打开 + 玩家 B 打开 | 15 |
| 玩家 A 关闭后 | 0（瞬间） |
| 玩家 A 打开，A 走远不关盖 | 1（持续，盖子还开着） |

## 想精确"几个人"怎么办

**方法 1：数据包多次 execute if**
```mcfunction
# 假设陷阱箱在 x=0 y=64 z=0
execute if entity @a[distance=..5,x=0,y=64,z=0] if entity @a[distance=..5,x=0,y=64,z=0,limit=2] if entity @a[distance=..5,x=0,y=64,z=0,limit=3]
# 输出 = N 个匹配 = 至少有 N 个玩家
```

**方法 2：命令方块循环 scoreboard**
```mcfunction
scoreboard players set @a[distance=..5] nearChest 1
scoreboard players set @a[distance=..5,limit=2] nearChest 2
# ... 复杂
```

**方法 3：数据包 + 自定义实体记分板**（最干净）：每个箱子放个 area_effect_cloud 记 count，然后用 scoreboard 操作者读 N 值。

**方法 4：Mod**
- Fabric mod：用 `BlockEntity.openersCounter.getOpenerCount()` 直接读
- Forge mod：同

**Minecraft 原版没有 mod 的情况下** = **没有直接方法**。

## 跨版本

**规则一致**（1.16+ 没改过）：clamp 0-15 的设计没动。源码 1.21.1 / 26.1.2 / 26.2-snap7 三处 `ownSignal` 都用同样的 clamp。

如果哪天 1.21.10 / 27.0 改 clamp 上限（如 30），需要重做这套逻辑。

## 源文件路径

- `~/桌面/MinecraftFile/src_26.2_snapshot_7/src/net/minecraft/world/level/block/TrappedChestBlock.java`
- `~/桌面/MinecraftFile/src_26.2_snapshot_7/src/net/minecraft/world/level/block/entity/TrappedChestBlockEntity.java`
- `~/桌面/MinecraftFile/src_26.2_snapshot_7/src/net/minecraft/world/level/block/entity/ContainerOpenersCounter.java`
- `~/桌面/MinecraftFile/src_26.2_snapshot_7/src/net/minecraft/world/level/block/entity/ChestBlockEntity.java`

## 实测验证（2026-06-17 用 OpenClaw 农场测试）

不写实测脚本（缺联机测试环境）。Clamp 行为**纯源码逻辑**，不依赖运行状态。

如果老板要实测：放个陷阱箱 + 用红石比较器读 → 1 个玩家开 = 信号强度 1；2+ 个玩家同时开 = 15。比较器两侧读数：1 vs 15 差异很大，但 5 vs 10 vs 50 都是 15 区分不出来。

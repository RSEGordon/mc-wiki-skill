# MC 杂项方块（仙人掌花 / 末影珍珠 chunk loading）—— 26.2 源码反编译验证

> **反编译日期**：2026-06-17
> **MC 版本**：26.2 release
> **反编译器**：CFR 0.152
> **方法**：从 `server-26.2.jar` 提取 bundled `META-INF/versions/26.2/server-26.2.jar`，CFR 反编译关键 class

## 1. 仙人掌花（Cactus Flower）—— 1.21.5+ 加入，26.2 沿用

### 1.1 生长常量（26.2 源码反编译 CactusBlock.java）

```java
public static final IntegerProperty AGE = BlockStateProperties.AGE_15;  // 0-15
public static final int MAX_AGE = 15;
private static final int MAX_CACTUS_GROWING_HEIGHT = 3;            // 仙人掌最大 3 格
private static final int ATTEMPT_GROW_CACTUS_FLOWER_AGE = 8;        // age=8 时尝试长花
private static final double ATTEMPT_GROW_CACTUS_FLOWER_SMALL_CACTUS_CHANCE = 0.1;
private static final double ATTEMPT_GROW_CACTUS_FLOWER_TALL_CACTUS_CHANCE = 0.25;
```

### 1.2 randomTick 逻辑（关键）

```java
protected void randomTick(BlockState state, ServerLevel level, BlockPos pos, RandomSource random) {
    BlockPos above = pos.above();
    if (!level.isEmptyBlock(above)) return;
    int height = 1;
    int age = state.getValue(AGE);
    while (level.getBlockState(pos.below(height)).is(this)) {
        if (++height != 3 || age != 15) continue;
        return;  // age=15 + height=3 → 永久卡住
    }
    if (age == 8 && this.canSurvive(this.defaultBlockState(), level, pos.above())) {
        double chance = height >= 3 ? 0.25 : 0.1;  // 关键三元
        if (random.nextDouble() <= chance) {
            level.setBlockAndUpdate(above, Blocks.CACTUS_FLOWER.defaultBlockState());
        }
    } else if (age == 15 && height < 3) {
        // 长高
        level.setBlockAndUpdate(above, this.defaultBlockState());
        level.setBlock(pos, state.setValue(AGE, 0), 260);
    }
    if (age < 15) {
        level.setBlock(pos, state.setValue(AGE, age + 1), 260);
    }
}
```

### 1.3 实际行为表

| 仙人掌高度 | pos 是哪层 | age 状态 | 行为 |
|------------|----------|----------|------|
| 1 格 | pos = 唯一 | age=8 | **10% 长花**（高度 < 3）|
| 2 格 | pos = 顶层 | age=8 | **10% 长花**（高度 < 3）|
| 3 格 | pos = 顶层 | age=8 | **25% 长花**（高度 >= 3，**不是 3 格以后**）|
| 3 格 | pos = 顶层 | age=15 | **return，永久卡住**（啥也不做）|

### 1.4 ⚠️ 重要真相：打了花之后会怎样

**3 格仙人掌**（最常见自动农场配置）：
- 长花 → age 8 → 9（age++ 还在跑）
- **打掉花** → 仙人掌 pos age 仍是 9
- age 9 → 10 → 11 → 12 → 13 → 14 → 15
- age=15 + height=3 → **return 永久卡住**
- **打了 1 次后这株永远不会再长花** —— 必须打掉顶层让新顶层 age=0 重新开始

**1-2 格仙人掌**：
- 长花 → age++ → ... → age=15
- age=15 + height < 3 → **触发长高**（变 2-3 格）→ age 重置 0
- 然后从 0 长到 8 → 再次 10% 长花

### 1.5 最佳自动农场周期

**34 分 6.45 秒** —— wiki 官方数据（刚好 age 从 0 涨到 8 的时间）

**循环设计**：
1. 仙人掌 chain 长到 3 格
2. 顶层 age=8 时 25% 长花
3. 玩家**打掉花 + 打掉顶层**（age=0 重新开始）
4. age 涨到 8 → 25% 长花
5. 循环

**或者**：玩家只打花不打顶层 → 顶层 age=15 后永远卡住 → **整株废掉**。

### 1.6 关键 wiki 数据

- 自然生成仙人掌有 **25% 概率**顶上有花（沙漠/恶地）
- 仙人掌花只能放在**完整中心支撑**的方块上（不能放花盆，MC-280104 标记 Invalid）
- 蜜蜂会被仙人掌花吸引（6 格内）但**会被仙人掌刺死** —— 提示：手动放在非仙人掌表面可避免
- 堆肥 30% 概率 +1，每组平均 2.74 个骨粉

## 2. 末影珍珠 Chunk Loading（26.2 沿用 1.21.9+ 行为）

### 2.1 关键字段与常量（26.2 源码反编译）

**TicketType**：
```java
public static final TicketType ENDER_PEARL = TicketType.register("ender_pearl", 40L, 14);
// timeout = 40L = 40 GT = 2 秒
// flags = 14（不含 FLAG_PERSIST = 1，但有别的）
```

**ServerPlayer.registerAndUpdateEnderPearlTicket**：
```java
public long registerAndUpdateEnderPearlTicket(ThrownEnderpearl enderpearl) {
    Level level = enderpearl.level();
    if (level instanceof ServerLevel) {
        ServerLevel enderPearlLevel = (ServerLevel)level;
        ChunkPos chunkPos = enderpearl.chunkPosition();
        this.registerEnderPearl(enderpearl);
        enderPearlLevel.resetEmptyTime();
        return ServerPlayer.placeEnderPearlTicket(enderPearlLevel, chunkPos) - 1L;
    }
    return 0L;
}

public static long placeEnderPearlTicket(ServerLevel level, ChunkPos chunk) {
    level.getChunkSource().addTicketWithRadius(TicketType.ENDER_PEARL, chunk, 2);
    return TicketType.ENDER_PEARL.timeout();
}
```

**关键参数**：
- `timeout = 40L` = 40 GT = **2 秒**
- `radius = 2` —— 强加载当前 chunk + **周围 2 chunk 半径**

### 2.2 ThrownEnderpearl.tick()（每 GT 续 ticket）

```java
public void tick() {
    // ...
    if ((--this.ticketTimer <= 0L 
         || previousChunkX != currentChunkX 
         || previousChunkZ != currentChunkZ) 
        && owner instanceof ServerPlayer) {
        serverPlayer.registerAndUpdateEnderPearlTicket(this);
    }
}
```

**翻译**：
- 每 GT 检查
- `ticketTimer <= 0`（2 秒到） **或** 跨 chunk → 重新注册 ticket

### 2.3 ⚠️ 关键：玩家 NBT 存末影珍珠

```java
// ServerPlayer.save 阶段
if (!this.enderPearls.isEmpty()) {
    for (ThrownEnderpearl enderPearl : this.enderPearls) {
        if (enderPearl.isRemoved()) continue;
        ValueOutput pearlTag = pearlsOutput.addChild();
        enderPearl.save(pearlTag);
        pearlTag.store("ender_pearl_dimension", Level.RESOURCE_KEY_CODEC, enderPearl.level().dimension());
    }
}
```

**翻译**：
- 玩家数据 NBT 存了所有末影珍珠 + **所在维度**
- 玩家退出时**保存**到 playerdata
- 玩家上线时**加载并 spawn**

### 2.4 1.21.9 引入的关键行为（26.2 继承）

**玩家退出存档再进，末影珍珠仍然会保持 chunk 加载**。

这是 **1.21.9** 引入的改动（26.2 完全继承）。

### 2.5 实际行为表

| 场景 | 行为 |
|------|------|
| 玩家在线，珍珠存在 | **每 2 秒续 ticket**，周围 2 chunk 强加载 |
| 玩家退出 | 珍珠 + 维度**存到 playerdata** |
| 玩家再进 | 珍珠**重新 spawn**，ticket 重新注册，**chunk 继续加载** |
| 珍珠被吃掉/捡起 | ticket 撤销，chunk 卸载 |

### 2.6 加载器对比

| 加载器 | 强加载范围 | 弱加载范围 | 重启存档是否保留 |
|--------|----------|----------|----------|
| 末影珍珠 | 当前 chunk | 周围 8 chunk | **是**（1.21.9+）|
| 下界门户 | 3×3 = 9 chunk | 周围 16 chunk | 是 |
| 漏斗矿车 | 当前 chunk | （无）| 是 |

**末影珍珠比漏斗矿车强，比下界门户弱** —— 单珍珠 + 8 chunk 弱加载是个不错的中间档。

### 2.7 重要警告

**末影珍珠 chunk loading 是玩家绑定的**：

- 玩家 A 扔的珍珠 → 跟玩家 A 的 playerdata
- 玩家 B 上线 → 玩家 A 的珍珠**不会自动帮 B 加载 chunk**
- 玩家 A 删号 / 重置 NBT → 珍珠消失 → **chunk 失去加载**

**所以**：要做永久 24/7 农场：
- **单玩家单机**：可以用末影珍珠（玩家下线，珍珠继续加载 chunk）
- **多人服务器**：得用漏斗矿车/下界门户（这些不绑玩家）

### 2.8 跨维度 chunk loading（详细）

**末影珍珠是按维度独立加载 chunk 的**：

| 玩家在维度 | 珍珠在维度 | 行为 |
|----------|----------|------|
| 主世界 | 主世界 | 珍珠 tick → 续 ticket → 主世界 chunk 加载 |
| 主世界 | 下界 | **珍珠在自己维度 tick**（不受玩家位置影响）→ 下界 chunk 加载 |
| 主世界 | 末地 | 同上 → 末地 chunk 加载 |
| 下界 | 主世界 | 玩家在下界 → 主世界珍珠仍 tick → 主世界 chunk 加载 |
| **玩家退出** | 任意维度 | 珍珠 + 维度存到 NBT，再进时**按维度分别 spawn** |

**关键源码机制**：

1. **每颗珍珠 tick() 用的是 `this.level()`**（珍珠所在维度）—— **不受玩家位置影响**
2. **ticket 注册到该维度的 chunk system** —— `enderPearlLevel.getChunkSource().addTicketWithRadius(...)`
3. **owner 跨维查找** —— `findOwnerIncludingDeadPlayer` 用 UUID 在所有维度找玩家
4. **存 NBT 时存维度** —— 上线时按维度分别 spawn
5. **NBT 不限制珍珠数** —— 玩家扔多少存多少（性能自然限制）

**源码佐证**（`ServerPlayer.loadAndSpawnEnderPearl`）：

```java
private void loadAndSpawnEnderPearl(ValueInput pearlInput) {
    Optional pearlLevelKey = pearlInput.read("ender_pearl_dimension", Level.RESOURCE_KEY_CODEC);
    if (pearlLevelKey.isEmpty()) return;
    ServerLevel pearlLevel = this.level().getServer().getLevel((ResourceKey)pearlLevelKey.get());
    if (pearlLevel != null) {
        Entity pearl = EntityType.loadEntityRecursive(pearlInput, pearlLevel, EntitySpawnReason.LOAD, ...);
        if (pearl != null) {
            ServerPlayer.placeEnderPearlTicket(pearlLevel, pearl.chunkPosition());
        }
    }
}
```

### 2.9 玩家 NBT 重置条件（导致末影珍珠失效）

**玩家 NBT 存在哪**：
- 单机：`saves/<世界名>/playerdata/<UUID>.dat`
- 服务器：`world/playerdata/<UUID>.dat`

**触发 NBT 重置/丢失的场景**：

| 操作 | 末影珍珠 | Chunk 加载 |
|------|----------|------------|
| 玩家正常退出 | **保存**到 NBT | 珍珠被保存，**下次上线继续加载** |
| 玩家被 ban | 保存到 NBT | **ban 期间 NBT 不加载**，解禁后复活 |
| 删整个 playerdata 文件 | **整文件删** | 末影珍珠 NBT 没了 → **chunk 失去加载** |
| `/data remove entity <玩家> ender_pearls` | **该 tag 删** | 末影珍珠消失 → **chunk 失去加载** |
| 玩家改 Mojang 账号 | **老 NBT 留下但用不到** | 改完账号瞬间 **chunk 失去加载** |
| `/clear <玩家>` | **不删珍珠**（clear 不到）| 珍珠仍在 NBT，**chunk 仍加载** |
| 删世界 | **NBT 全丢** | 失去加载 |
| 维度 mod 卸载（自定义维度）| **该维度珍珠被 skip** | log warn "Trying to load ender pearl without level being loaded" |
| 末地永久空岛（Mod 修改）| **末地珍珠卡死** | spawn 时 warn skip，但 NBT 不会自动删，**永久残留** |

**最易踩的 3 个坑**：

1. **想清末影珍珠但保留其他数据** → 用 `/data remove entity <玩家> ender_pearls`，**别删整个 playerdata**
2. **多人服务器 A 想用 B 的农场** → 珍珠绑 A 的 NBT，**B 上线不能接管 A 的珍珠加载器**。要让 B 接管必须 A 自己扔新珍珠
3. **改 Mojang 账号 = 自动失去所有珍珠加载器** —— 这是常被忽略的坑

### 2.10 卡死珍珠永久残留（1.21.9+ 风险）

**不像老版本**（1.21.9 之前玩家退服珍珠直接消失），**新版本末影珍珠永久存 NBT**：

- 珍珠**困在岩浆/基岩/虚空边界** → `discard()` 不会被触发
- NBT 里 `enderPearl.isRemoved()` 仍是 false → **NBT 永远存着**
- 下次上线 spawn → 又卡住 → 又存 → **NBT 越来越大**

**解决办法**：
- 玩家手动 `/data remove entity <自己> ender_pearls` 清
- 服务器 mods 定期清 NBT（Paper 有 `ender_pearls` 清理插件）
- 早期介入：扔珍珠时**确保位置安全**（不靠岩浆/基岩/虚空）

## 3. 26.2 关键反编译文件位置

```
/tmp/mc_source/
├── server-26.2.jar              (60.9MB, bundler)
├── server-26.2-real.jar         (24.9MB, real class)
├── decompiled/
│   ├── CactusBlock.class
│   ├── CactusFlowerBlock.class
│   ├── ThrownEnderpearl.class
│   ├── ServerPlayer.class
│   ├── TicketType.class
│   └── TicketType$Flags.class
├── Cactus.java                  (CFR 反编译)
├── CactusFlower.java
├── EnderPearl.java
├── ServerPlayer.java
└── TicketType.java
```

## 4. 适用版本

- 26.2 release（2026-06-16）
- 仙人掌花：1.21.5+ 加入（25w06a），26.2 沿用
- 末影珍珠 chunk loading 1.21.9+ 保留到 26.2

## 5. 关联资源

- `gaming/minecraft-snapshot-decompile` skill — 反编译工作流
- `gaming/minecraft-wiki` skill — 知识库
- `gaming/minecraft-wiki-kb` skill — KB 维护
- `references/minecraft-version-changelog-analysis.md` — 26.2 changelog 解析工作流
- `references/minecraft-stem-fruit-26.2-source-verified.md` — 茎/瓜结果机制

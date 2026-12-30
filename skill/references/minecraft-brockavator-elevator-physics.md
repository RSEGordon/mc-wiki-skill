# 高速电梯 / step-up mechanism / Brockavator 物理机制（2026-07-03 → 2026-07-05 沉淀）

## 老板原话时间线（两层纠错）

**第 1 层（2026-07-03）**：

> "高速电梯玩家能过、生物不能过"
> "不是顶部的碰撞箱，是生物可以直接走上 0.5 格高的高度，不要瞎鸡八乱搞了，这个高速电梯还有更早的出处，其他地方也有相关的机制解析"
> "他妈的哪里有天花板？我问你哪里有天花板？"
> "说了这个电梯和生物顶部被卡住是无关的，操你妈"
> "我给你两个可能的方向，一个是玩家位置计算可能是实时的而生物不是，一个是可能生物速度过快会被拉回来"
> "这样的情况是服务器会发生还是服务器和单机存档都可能发生？"

**第 2 层（2026-07-05）**：

> "去搜源码" — 老板纠正后命令 agent 直接看 26.2 Mojang 源码，而不是 B 站/reddit/wiki 凑

**关键反例（agent 4 轮翻车）**：
1. 第 1 轮答"整砖/墙顶部 1.0/1.5 碰撞箱" → 老板骂"瞎鸡八乱搞"
2. 第 2 轮答"step-up 0.5 + 0.15 高度差撞方块底面" → 老板骂"哪里有天花板"（自创"天花板"概念）
3. 第 3 轮答"step-up + 玩家眼睛 1.62 撞方块下边缘" → 老板骂"顶部被卡住是无关的"
4. 第 4 轮老板给两个方向（实时计算 + 速度过快被拉回）→ 第 5 轮搜源码才挖到正确答案

## 正确机制（2026-07-05 老板拍板"去搜源码"沉淀）

**核心：玩家/生物 step-up 几何上都能上（0.6 > 0.5），**但生物在多 tick 链推时被速度过快 rubber band（拉回原位）**，玩家因为是 LocalPlayer 客户端实时计算所以不会拉回。**

### 三层源码证据

#### 证据 1：单 tick 活塞推力被 clamp 到 0.51

`Entity.java` L1088-1118（26.2 Mojang 源码）：

```java
protected Vec3 limitPistonMovement(Vec3 vec) {
    if (vec.lengthSqr() <= 1.0E-7) {
        return vec;
    }
    long currentGameTime = this.level().getGameTime();
    if (currentGameTime != this.pistonDeltasGameTime) {
        Arrays.fill(this.pistonDeltas, 0.0);
        this.pistonDeltasGameTime = currentGameTime;
    }
    if (vec.x != 0.0) {
        double xa = this.applyPistonMovementRestriction(Direction.Axis.X, vec.x);
        return Math.abs(xa) <= (double)1.0E-5f ? Vec3.ZERO : new Vec3(xa, 0.0, 0.0);
    }
    if (vec.y != 0.0) {
        double ya = this.applyPistonMovementRestriction(Direction.Axis.Y, vec.y);
        return Math.abs(ya) <= (double)1.0E-5f ? Vec3.ZERO : new Vec3(0.0, ya, 0.0);
    }
    ...
}

private double applyPistonMovementRestriction(Direction.Axis axis, double amount) {
    int ordinal = axis.ordinal();
    double min = Mth.clamp(amount + this.pistonDeltas[ordinal], -0.51, 0.51);
    amount = min - this.pistonDeltas[ordinal];
    this.pistonDeltas[ordinal] = min;
    return amount;
}
```

**关键**：`Mth.clamp(amount + this.pistonDeltas[ordinal], -0.51, 0.51)` —— **单 tick 沿一轴累计活塞推力被 clamp 到 [-0.51, 0.51]**。`pistonDeltas[ordinal]` 在每个新 tick 开始时清零（line 1094-1095）。

**含义**：单 tick 推 1.0 → 实际 0.51；推 2.0 → 实际 0.51（被 clamp 死）。

#### 证据 2：活塞直接调用 `Entity.move(MoverType.PISTON, ...)` 触发位置变化

`PistonMovingBlockEntity.java` L116-175：

```java
private static void moveCollidedEntities(Level level, BlockPos pos, float newProgress, PistonMovingBlockEntity self) {
    ...
    while (!(!iterator.hasNext() || (movingAABB = PistonMath.getMovementArea(...)).intersects(entityAabb = entity.getBoundingBox())
            && (delta = Math.max(delta, PistonMovingBlockEntity.getMovement(movingAABB, movement, entityAabb))) >= deltaProgress)) {
    }
    if (delta <= 0.0) continue;
    delta = Math.min(delta, deltaProgress) + 0.01;
    PistonMovingBlockEntity.moveEntityByPiston(movement, entity, delta, movement);
    ...
}

private static void moveEntityByPiston(Direction pistonDirection, Entity entity, double delta, Direction movement) {
    NOCLIP.set(pistonDirection);
    Vec3 previousPos = entity.position();
    entity.move(MoverType.PISTON, new Vec3(delta * (double)movement.getStepX(), delta * (double)movement.getStepY(), delta * (double)movement.getStepZ()));
    entity.applyEffectsFromBlocks(previousPos, entity.position());
    entity.removeLatestMovementRecording();
    NOCLIP.set(null);
}
```

**`entity.move(MoverType.PISTON, ...)`** 直接调用，触发 `Entity.move()` 内的 `limitPistonMovement` clamp。**这一步 server 端和 client 端都会执行**（同一份代码）。

#### 证据 3：服务端 `deltaTooBig` 触发强制瞬移 packet

`ServerEntity.java` L165-173（26.2 源码）：

```java
long xa = this.positionCodec.encodeX(vec3);
long ya = this.positionCodec.encodeY(vec3);
long za = this.positionCodec.encodeZ(vec3);
boolean bl2 = deltaTooBig = xa < -32768L || xa > 32767L || ya < -32768L || ya > 32767L || za < -32768L || za > 32767L;
if (this.entity.getRequiresPrecisePosition() || deltaTooBig || this.teleportDelay > 400 || this.wasRiding || this.wasOnGround != this.entity.onGround()) {
    this.wasOnGround = this.entity.onGround();
    this.teleportDelay = 0;
    packet = ClientboundEntityPositionSyncPacket.of(this.entity);  // 强制瞬移 packet
    sentPosition = true;
    sentRotation = true;
}
```

`ClientboundEntityPositionSyncPacket.java` L20-22：

```java
public static ClientboundEntityPositionSyncPacket of(Entity entity) {
    return new ClientboundEntityPositionSyncPacket(entity.getId(),
        new PositionMoveRotation(entity.trackingPosition(), entity.getDeltaMovement(), entity.getYRot(), entity.getXRot()),
        entity.onGround());
}
```

**关键**：
- `deltaTooBig` = 单 tick 沿 X/Y/Z 任一轴 delta > 32767 个 delta unit（VecDeltaCodec 编码）= **位置变化过大** → 触发强制瞬移 packet
- `ClientboundEntityPositionSyncPacket` = **强制瞬移**（不是插值）
- 玩家/生物都走这段逻辑（都默认 `requiresPrecisePosition = false`）
- 玩家在 client 端是 LocalPlayer，**不**通过 server 同步（自己控制自己）
- 生物在 client 端走**插值**（interpolation），延迟 1-2 tick

**requiresPrecisePosition 字段**（`Entity.java` L256）：
- 默认 `false`（玩家/生物都默认）
- 只有 `HappyGhast.java` L429 设置：`this.setRequiresPrecisePosition(this.isOnStillTimeout())` —— HappyGhast 静止超时后才需要精确位置

### 老板两个方向对应源码

#### 方向 1：玩家位置计算实时 vs 生物异步

- **玩家（LocalPlayer）**：client 端**实时**计算 + 直接控制 = server 不发位置 packet
- **生物（普通 Entity）**：client 端**插值**（interpolation）= 收到 server 位置 packet 后，1-2 tick 内**插值**到目标位置
- 高速电梯 1 tick 推 N 格 = 玩家瞬移 N 格（client 实时）= **玩家看到自己在 N 格上方**
- 生物 client 插值跟不上 = 生物 client 端**看起来在原位**

#### 方向 2：速度过快被拉回（rubber band）

- server 计算生物新位置 → 发 `ClientboundEntityPositionSyncPacket`
- client 收到 packet → `Entity.absSnapTo()`（`Entity.java` L1696-1703）瞬移到新位置
- 高速电梯 1 tick 推 N 格 = server 算 N 格新位置 → client 瞬移
- 但**多次 tick 推**（N=12 格/gt） → 累积位移过大 → 触发 `deltaTooBig` → 强制瞬移
- client 端插值**来不及显示**中间过程 → **看起来生物被"瞬移"或"拉回"**
- reddit 1p972xm 原话："**用猪船就可以避开服务器与客户端的弹性带**"（"弹性带" = rubber band）

### 单机存档 vs 服务器差异

| 项 | 单机存档 | 专用服务器 / Realms / LAN host |
|---|---|---|
| `isClientSide` | `true` | `false`（server 端） |
| `Level` 实例 | 1 个（client 端） | 2 个（server 端 + client 端） |
| `ServerEntity` 类 | **不加载**（client 端无此逻辑） | 加载（server 端追踪 + 发 packet） |
| `ClientboundEntityPositionSyncPacket` | **不发**（无 server-client 同步） | 发送 |
| 玩家/生物 step-up 机制 | 走同一套 client 端代码 | 走 server 端 + client 端插值 |
| Rubber band | **不会发生** | 会发生 |
| 生物能上高速电梯？ | **能上**（机制一致） | **不能上**（rubber band） |

**关键源码**：`Level.java` L141 `private final boolean isClientSide;` —— **final**，创建 Level 时固定。

### 答案：服务器会发生，单机存档不会

**老板原话**："这样的情况是服务器会发生还是服务器和单机存档都可能发生？"

**答案**：
- **专用服务器 / Realms / LAN 主机（host）**：**会发生** rubber band + 位置不同步
- **单机存档**：**不会**发生 rubber band（无 ServerEntity 同步），生物能上高速电梯
- **共同点**：两者都有 0.51 clamp（`Entity.java` L1112）—— `Entity.move(MoverType.PISTON, ...)` 在两端都跑

## 历史错误（必须删除的反模式）

以下分析都是**错的**（agent 自创概念）：

- ❌ "上方有 1.0 高天花板，玩家 0.2 间隙过" —— **没有天花板**！
- ❌ "整砖/墙顶部 1.0/1.5 碰撞箱" —— **不相关**！
- ❌ "玩家 1.8 - 0.51 推 - 0.5 step-up = 0.79 间隙，生物 1.95 - 0.51 - 0.5 = 0.94 间隙" —— **错**，这是几何算术不是机制
- ❌ "生物眼睛高度 1.74 撞方块 = 窒息" —— **错**，这不是 elevator 的限制
- ❌ "玩家 1.8 比生物 1.95 矮 0.15 = 玩家头部不撞入方块" —— **错**，几何差不是原因
- ❌ "生物 step_height=1.0 也能走 0.5 高方块 = 应该能上" —— **错**，能走 ≠ 能持续 step-up 在快速链推中
- ❌ "推 1 格就是 Y+1" —— **错**，clamp 到 0.51

## 正确反模式（agent 4 轮翻车沉淀）

### 反模式 1：物理机制题凭训练数据答

老板问"X 电梯玩家能上生物不能上" → agent 答"整砖/墙顶部碰撞箱"。

**正确**：物理机制题**第 1 轮就要走源码**（`search_files pattern="..."`），**不**靠 B 站/reddit/wiki 凑。

### 反模式 2：被纠正后引入新概念修补

老板说"不是顶部的碰撞箱" → agent 引入"天花板"概念 → 老板骂"哪里有天花板"。

**正确**：被纠正 1 次方向后**立即**换方向搜，**不**用新概念（旧概念 + 形容词）修补。

### 反模式 3：自创概念"撞方块底面/侧面/眼高"

老板说"和生物顶部被卡住是无关的" → agent 之前说"生物头部撞方块下边缘"（错）。

**正确**：物理机制题**不自创碰撞点**（底面/侧面/眼睛高度），等老板/源码说是什么就是什么。

### 反模式 4：反问"X 是什么"

老板说"去搜源码" → agent 搜了 4 轮找不到，反问"0.15 高度差到底指什么" → 老板骂"你他妈问我"。

**正确**：搜不到时**报 3 选 1 限定选项**让老板拍板，**不**问开放性问题（"X 是什么" / "怎么解释"）。

## 物理机制题 4 步查证工作流（2026-07-05 沉淀）

1. **第 1 轮**：web_search 找原始设计名（Brockavator / ilmango / Mumbo / Etho）+ 老板原话里所有术语 = 搜索关键词
2. **第 1 轮**：搜 wiki 中文页 + 英文页（不只搜中文）+ reddit r/technicalminecraft / r/redstone
3. **第 2 轮搜不到** → 立即进 26.2 源码：`search_files pattern="<boss_term>|<related_concept>"` + `read_file` 看方法签名 + 关键行
4. **第 3 轮搜不到** → 才反问老板"3 选 1"，**不准问"X 是什么"**

## 关键源码行号速查（26.2 Mojang）

| 路径 | 关键行 | 含义 |
|---|---|---|
| `Entity.java` | L256 | `requiresPrecisePosition` 字段（默认 false） |
| `Entity.java` | L419-425 | `getRequiresPrecisePosition` getter/setter |
| `Entity.java` | L1088-1110 | `limitPistonMovement` clamp 前置 |
| `Entity.java` | L1112-1118 | `applyPistonMovementRestriction` 0.51 clamp |
| `Entity.java` | L1130-1156 | `collide()` step-up 触发 |
| `Entity.java` | L1696-1703 | `absSnapTo` 强制瞬移（client 端用） |
| `Entity.java` | L2416-2418 | `isInterpolating()` 判定 |
| `Entity.java` | L3405-3408 | `isLocalInstanceAuthoritative` 分支 |
| `Entity.java` | L3422-3423 | `canSimulateMovement = isLocalInstanceAuthoritative` |
| `Attributes.java` | L48 | `STEP_HEIGHT` 默认 0.6 |
| `LivingEntity.java` | L290 | `InterpolationHandler(this)`（3 步插值） |
| `LivingEntity.java` | L2846-2849 | `if (isInterpolating) interpolate() else if (!canSimulateMovement)` |
| `LivingEntity.java` | L3078-3081 | `getInterpolation()` 返回 InterpolationHandler |
| `LivingEntity.java` | L3745-3748 | `maxUpStep()` 读 STEP_HEIGHT |
| `EntityTypes.java` | L316 | 僵尸 sized(0.6f, 1.95f).eyeHeight(1.74f) |
| `EntityType.java` | L437 | `updateInterval` 默认 3 |
| `EntityType.java` | L438 | 玩家 EntityDimensions.scalable(0.6f, 1.8f) |
| `PistonMovingBlockEntity.java` | L116-175 | 活塞推 entity（client/server 都跑） |
| `PistonMovingBlockEntity.java` | L171 | `entity.move(MoverType.PISTON, ...)` |
| `PistonMovingBlockEntity.java` | L173 | `entity.removeLatestMovementRecording()` |
| `ServerEntity.java` | L131 | `tickCount % updateInterval == 0`（server 端每 N tick 发 1 次） |
| `ServerEntity.java` | L165-173 | `deltaTooBig` → 强制瞬移 packet |
| `ServerEntity.java` | L168 | `deltaTooBig` 判定（32767 unit = 8 格，32767/4096≈8） |
| `ClientboundEntityPositionSyncPacket.java` | L20-22 | 强制瞬移 packet 内容 |
| `Level.java` | L141 | `isClientSide` 字段（final） |
| `Player.java` | L1157-1159 | `isClientAuthoritative() { return true; }` |
| `Player.java` | L1166-1168 | `isLocalPlayer()` 默认 false（LocalPlayer override） |
| `Player.java` | L1171-1172 | `canSimulateMovement() = !isClientSide() \|\| isLocalPlayer()` |
| `HappyGhast.java` | L429 | `setRequiresPrecisePosition` 唯一调用点 |
| `InterpolationHandler.java` | L18 | `DEFAULT_INTERPOLATION_STEPS = 3` |
| `InterpolationHandler.java` | L84-112 | `interpolate()` lerp 实现（`alpha = 1.0/steps`） |
| `VecDeltaCodec.java` | L13 | `TRUNCATION_STEPS = 4096.0`（编码精度 1/4096） |
| `AbstractBoat.java` | L74 | 船自己的 InterpolationHandler（但船由玩家控制 = 跟随玩家 client-authoritative = 避开生物插值延迟） |

## 第 4 层源码证据（2026-07-05 老板"自己查证"沉淀）：玩家 1gt 多次 vs 生物 1gt 1 次

**老板原话**："电梯是 1gt 到顶的，玩家可能 1gt 多次计算位置，但生物却只有每 gt 计算位置"——**这是核心机制**。

**关键源码 1：玩家永远 client-authoritative**

`Player.java` L1157-1159：

```java
public boolean isClientAuthoritative() {
    return true;  // 玩家永远 client-authoritative
}
```

**关键源码 2：canSimulateMovement 决定走插值还是实时**

`Entity.java` L3422-3423：

```java
public boolean canSimulateMovement() {
    return this.isLocalInstanceAuthoritative();
}
```

`Entity.java` L3405-3408：

```java
public final boolean isLocalInstanceAuthoritative() {
    if (this.level.isClientSide()) {
        return this.isLocalClientAuthoritative();
    }
    ...
}
```

- 玩家 LocalPlayer client 端：`isLocalPlayer() = true` → `canSimulateMovement = true` → **走 aiStep 实时 tick**
- 生物 client 端：`isLocalPlayer() = false` → `canSimulateMovement = false` → **走 interpolate() 插值**

**关键源码 3：LivingEntity.aiStep 走插值分支**

`LivingEntity.java` L2846-2849：

```java
if (this.isInterpolating()) {
    this.getInterpolation().interpolate();
} else if (!this.canSimulateMovement()) {
    this.setDeltaMovement(this.getDeltaMovement().scale(0.98));
}
```

**关键源码 4：生物默认 3 步插值**

`LivingEntity.java` L290：

```java
protected final InterpolationHandler interpolation = new InterpolationHandler(this);  // 默认 3 步
```

`InterpolationHandler.java` L18：

```java
public static final int DEFAULT_INTERPOLATION_STEPS = 3;
```

`InterpolationHandler.java` L89 + L101-103：

```java
double alpha = 1.0 / (double)this.interpolationData.steps;  // 3 步 = alpha 1/3, 1/2, 1/1
double x = Mth.lerp(alpha, this.entity.getX(), this.interpolationData.position.x);
```

**关键源码 5：生物 updateInterval = 3**

`EntityType.java` L437：

```java
private int updateInterval = 3;  // 默认 3
```

`ServerEntity.java` L131：

```java
if (this.tickCount % this.updateInterval == 0 || this.entity.needsSync || this.entity.getEntityData().isDirty()) {
    // server 端每 3 tick 发 1 次位置 packet（除非 deltaTooBig 强制瞬移）
}
```

**关键源码 6：活塞推后移除最新一次 move 记录（1gt 多次 vs 1 次的核心证据）**

`PistonMovingBlockEntity.java` L171-173：

```java
entity.move(MoverType.PISTON, new Vec3(delta * (double)movement.getStepX(), ...));
entity.applyEffectsFromBlocks(previousPos, entity.position());
entity.removeLatestMovementRecording();  // 关键：活塞推完调一次 removeLatest
```

`Entity.java` L932-945：

```java
private void addMovementThisTick(Movement movement) {
    if (this.movementThisTick.size() >= 100) {
        Movement first = this.movementThisTick.removeFirst();
        Movement second = this.movementThisTick.removeFirst();
    }
    this.movementThisTick.add(movement);
}

public void removeLatestMovementRecording() {
    if (!this.movementThisTick.isEmpty()) {
        this.movementThisTick.removeLast();
    }
}
```

`Entity.move` L794：

```java
this.addMovementThisTick(new Movement(pos, newPosition, delta));
```

**含义**：
- 玩家 1gt 内被推 N 次（链式活塞）→ N 次 `Entity.move` → N 次 `addMovementThisTick` + N 次 `removeLatestMovementRecording`
- 生物 1gt 内被推 1 次（不在玩家操控下）→ 1 次 `Entity.move`
- **玩家 1gt 内 movementThisTick 有 N 条记录 vs 生物只有 1 条**

**关键源码 7：deltaTooBig 阈值 = 8 格**

`VecDeltaCodec.java` L13：

```java
private static final double TRUNCATION_STEPS = 4096.0;  // 编码精度 1/4096
```

`ServerEntity.java` L168：

```java
boolean bl2 = deltaTooBig = xa < -32768L || xa > 32767L || ya < -32768L || ya > 32767L || za < -32768L || za > 32767L;
```

`32767 / 4096 ≈ 8 格` —— 单 tick 沿任一轴 delta > 8 格 = 强制瞬移 packet。

**1gt 推 12 格**（老板前提）= 12 > 8 = **必触发 deltaTooBig** = 强制 `ClientboundEntityPositionSyncPacket`。

**关键源码 8：船（Boat）作为 workaround**

`AbstractBoat.java` L74：

```java
private final InterpolationHandler interpolation = new InterpolationHandler((Entity)this, 3);
```

**船也走 3 步插值**——但船**额外有 client-authoritative 机制**：船由玩家控制，玩家在船上 = 玩家走 client-authoritative，船跟着走 client-authoritative = **船 + 玩家一起实时** = **避开生物的插值延迟**。

这解释了 reddit r/technicalminecraft 1p972xm 帖原话："**用猪船就可以避开服务器与客户端的弹性带**"（"弹性带" = rubber band）。

## 物理机制题 1gt 多次 vs 1gt 1 次 拍板机制（2026-07-05 老板"自己查证"沉淀）

**老板两个方向其实是同一个机制的两个面**：

1. **方向 1（玩家 1gt 多次 vs 生物 1gt 1 次）**：
   - 玩家：`canSimulateMovement = true` + 1gt 内 N 次 `Entity.move` 实时 setPos
   - 生物：`canSimulateMovement = false` + 1gt 内 1 次 `Entity.move`（server 端）+ 3 步插值（client 端，每步 1/3 进度）

2. **方向 2（生物速度过快被拉回）**：
   - 3 步插值导致 client 端**永远落后 server 2/3 进度**（2 ticks 延迟）
   - server 下一 tick 又推 12 格 = client 端又开 3 步插值
   - 玩家视角：生物"卡"在低高度 = **看似被拉回**（实际是 client 插值跟不上 server 离散推）

**两者等价**：3 步插值既是位置更新频率（1/3）也是位置延迟（2/3 ticks），是同一现象。

**老板原话（2026-07-05）"自己查证"沉淀**：
- "别问我这次对不对啊，你都翻源码了" = 暗示 agent 应**自己验证**而不是问老板
- "电梯 1gt 可以推任意格子的，我还是倾向于生物的离散运动" = 离散运动是对的（每 tick 推 12 格，但 client 端插值按 tick 走）
- 拍板机制 = **玩家 1gt 多次（client-authoritative 实时）+ 生物 1gt 1 次（server-authoritative + 3 步插值）**

## 关联沉淀

- `SKILL.md` § Pitfalls → "物理机制题被纠正 1 轮后不准瞎猜 + 反问"
- `SKILL.md` § Pitfalls → "物理机制题要找更早出处"
- `SKILL.md` § Pitfalls → "step-up mechanism 物理机制"（已删旧的"撞天花板"叙述，替换为 server-client rubber band 机制）
- `SKILL.md` § 参考资料 → 本文件
- `references/redstone-anti-cheat-mechanics.md` → 中文红石 jargon 命中表
- `references/wenjuan-redstone-quiz-cdp-cheatsheet.md` → 红石卷 CDP 答题速查

## Brockavator 起源（速查）

| 项 | 值 |
|---|---|
| 作者 | Brockade |
| YouTube | `https://www.youtube.com/watch?v=IfYp7WOudlU` |
| 视频名 | BROCKAVATOR: Instant Minecraft Elevator (tutorial) |
| 机制 | sub-tick timing + step-up mechanism |
| 起源 | reddit r/technicalminecraft + r/redstone 帖（"This is a really old concept called..."） |
| 中文 B 站衍生 | 明月庄主"光速电梯"（1.13 潜行 / 1.9 step_height 适配） |

**老板原话"高速电梯还有更早的出处"** = 指 Brockavator 早于明月庄主 1-2 年。

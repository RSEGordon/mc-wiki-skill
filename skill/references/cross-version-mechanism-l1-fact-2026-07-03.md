# 跨版本机制题 L1 fact 答题模板实战（2026-07-03 老板"26.1 后地狱门加载器失效"实战）

**适用场景**：老板问"X 版本后 Y 机制是否变了 / 是否失效"类问题。

## 实战案例：7-03 老板问"MC 26.1 后地狱门加载器失效了？是真的吗？"

**问题类型**：机制题 + 跨版本对比 + 中文社区术语（"加载器"）。

**走 3 源查证**（按 `minecraft-wiki` skill 工作流 Step 1-5）：
1. **ChromaDB v3 查**（KB 命中 = 0.498 距离）→ "These chunks remain loaded for 15 seconds but this timer gets refreshed each time the entity passes through the portal... This can be used to permanently load chunks, creating a 'chunk loader'"
2. **4 个版本源码 grep**（26.1.2 / 26.2-rc-1 / 26.3-snap1 / 26.3-snap2）→ `TicketType.PORTAL = register("portal", 300L, 15)` 完全一致
3. **Changelog grep**（26.1 / 26.2 / 26.3 release + snapshot）→ 0 条机制改动

**答 L1 fact 的 4 段**：

### 1. L1 fact 直接答

**直接答 + 源码行号 + 关键常量**。

**26.1 之后地狱门加载器没失效**——`net/minecraft/server/level/TicketType.java` L23-26（4 个版本完全一致）：

```java
public static final TicketType PORTAL = register("portal", 300L, 15);
```

300L = 300 ticks = 15 秒 timeout，level = 15 加载等级。

### 2. 数字例子 + 场景

- 3 chunk 半径 = 7×7 = 49 chunk
- 标准用法：主世界地狱门漏斗矿车漏斗链，每 15 秒内自动喂 1 个物品通过门 → 下界目的地 49 chunk 永远 loaded
- 反例：末影珍珠穿过末地门到外岛 → 30 秒后外岛还 loaded

### 3. 跨版本对比表

**所有版本** + 关键行号 + 行为一致性：

| 版本 | TicketType.PORTAL 行为 | TICKET_RADIUS | Entity.java 调用 |
|------|----------------------|---------------|------------------|
| 26.1.2 | `register("portal", 300L, 15)` | 3 | L3126 |
| 26.2-rc-1 | 同上 | 3 | L3026 |
| 26.3-snapshot-1 | 同上 | 3 | L3039 |
| 26.3-snapshot-2 | 同上 | 3 | L3039 |

**完全一致 = 没有任何 patch / 改动**。

### 4. 源码证据（少量）

3-8 行 + 1-2 句解释，**不要把整个方法搬过来**。

### 5. Changelog 证据

26.1 / 26.2 / 26.3 release + snapshot 全文 grep `nether portal|portal chunk|chunk loader` → 0 条机制改动，只有 2 个无关 bug fix（26.1 末地传送门渲染 + 26.2 字符串大小写）。

## 关键点

- **不要凭训练数据答**——直接查本地源码（4 个反编译版本）+ KB + changelog = 3 源
- **答 L1 fact 不要"重写" wiki**——直接引用 KB 原文 + 少量源码佐证
- **跨版本对比表** = 直观 + 稳态
- **结论 = 1 句**（"假的 / 26.1 之后没失效"） + 老板原话原句**回推**（"X 是谣言 / 别拆 Y"）

## 反模式

- ❌ 凭印象答"差不多 X 桶/小时"（7-03 实战反例：26.1 后是否失效 = 不能"差不多没改" = 必须源码 confirm）
- ❌ 拿训练数据（"MC 1.18 加了 / MC 1.20 改了"）——5+ 年旧机制可能已废
- ❌ 只查 wiki 不查源码（KB 命中 ≠ 完全 = 26.1 → 26.3 之间可能有 patch 改过）

## 实战参考

- `minecraft-wiki` skill "Step 4 跨版本对比"段
- `references/release-mechanics-1.21-26.2.md` 跨版本机制改动速查
- 7-03 实战 transcript（reflection 7-03 lessons.md）

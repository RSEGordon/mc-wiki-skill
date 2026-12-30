# 2026-07-03 "X 后 Y 失效" 类问题答题模板

## 触发场景

老板问"X 版本后 Y 机制失效了吗？""听说 Z 不工作了是不是真的？"——任何**"传言/失效/改了没"**类问题。

## 标准工作流（5 步走完）

### Step 1：拆关键词 + 定位源码类

- `X` = 版本边界（26.1 / 26.1.2 / 26.2-rc-1 等）
- `Y` = 机制名（地狱门加载器 / 红石粉更新 / 凋灵骷髅生成等）
- 立即定位 `net/minecraft/...` 里相关类名（如 `NetherPortalBlock` / `TicketType` / `PortalForcer` / `Entity.java`）

### Step 2：跨版本源码 grep 对比（**必查 ≥ 3 个版本**）

```bash
# 4 个版本同时 grep 同一行代码
for ver in 26.1.2 26.2-rc-1 26.3_snapshot_1 26.3-snapshot-2; do
  grep -n "<关键常量名>\|<关键方法签名>" ~/桌面/MinecraftFile/src_$ver/{net/,}minecraft/<类路径> 2>/dev/null
done
```

**判别**：
- 4 个版本完全一致 → 机制没改过，可以直接答"假的"
- 有 patch 差异 → 列 diff 让老板自己看
- 行为变了但常量没变 → 可能是调用点变了，要继续追调用链

### Step 3：本地 Wiki changelog grep（**0 改动才算完整证据**）

```bash
cd ~/桌面/MinecraftFile && for f in Wiki/pages/Java*<ver>*.txt; do
  if [ -f "$f" ]; then
    grep -i "<机制关键词>\|<类名>\|<gamerule名>" "$f" 2>/dev/null
  fi
done
```

**判别**：
- 0 命中 → "changelog 没找到该机制任何相关改动"
- 命中但内容是 bug 修复（渲染 / 字符串）→ 列出来但说明**与机制无关**
- 命中且内容是机制改动 → 答"有改，X 版本 Y 改成了 Z"

### Step 4：KB 知识库查（兜底，机制类问题通常命中）

```python
import sys
sys.path.insert(0, '/home/rsegordon/.local/lib/python3.12/site-packages')
import chromadb
client = chromadb.PersistentClient(path='/home/rsegordon/桌面/MinecraftFile/Base/chroma_db')
coll = client.get_collection('minecraft_wiki_v3')
r = coll.query(query_texts=['<英文查询>'], n_results=3)
# 看 distance + lang + title
```

### Step 5：整理答案（4 段式）

按 minecraft-wiki skill "答题模板" 走：
- L1 fact = **直接答真假 + wiki 原文佐证**
- 数字例子 = 至少 1 个实物场景
- 跨版本验证 = 4 个版本源码对比表
- 源码验证 = 3-8 行关键代码 + 1-2 句解释

**末段**（重要）：**"源码 + changelog 都没改过，机制稳态"**——老板问"失效"就是要这句定心。

## 实战案例（2026-07-03 地狱门加载器）

**问题**：MC 26.1 后地狱门加载器失效了？

**走完整 5 步**：

1. 拆：`地狱门` = Nether Portal / `加载器` = chunk loader = `TicketType.PORTAL` + `TICKET_RADIUS`
2. 跨版本 grep：`TicketType.java:PORTAL = register(...)` + `PortalForcer.java:TICKET_RADIUS` + `Entity.java:addTicketWithRadius` → 4 个版本（26.1.2 / 26.2-rc-1 / 26.3-snap1 / 26.3-snap2）**完全一致**
3. changelog grep `nether portal|portal chunk|chunk loader` → 26.1 / 26.2 / 26.3 **0 命中**（只 2 个无关 bug 修复：endmen 末地传送门渲染 + 字符串大小写）
4. KB 命中 `Nether Portal` 页 0.498 距离："chunks remain loaded for 15 seconds... can be used to permanently load chunks"
5. 答 4 段：L1 答"假的" / 数字例子（漏斗链 15s refresh）/ 跨版本表 / 源码 3 行 + 1 句"反引号里面不需要"——15s timeout + radius 3

**关键源码**（`TicketType.java` L23-26）：
```java
public static final TicketType PORTAL = register("portal", 300L, 15);
```
timeout = 300L = 15 秒，4 个版本完全一致。

## 答题节奏

**老板问"X 失效了吗"** = 一轮答完不反问。**5 步全跑 + 答完报"假/真/有改"** = 干净利落。

**老板 7/03 拍板："我操你妈的"**——不翻车 = 5 步齐 + 源码 + changelog 0 命中 + KB 0.498 距离命中 + 4 段式 + 末段"源码 + changelog 都没改过" = 6 件套全跑通 = 一次到位。

## 反例（不要做）

- ❌ 只 grep 当前最新版本（26.3-snap2）就答"没改"——老板要的是"X 之后"的全量对比
- ❌ 只查 changelog 不查源码——changelog 可能漏写
- ❌ 凭印象答"应该没改"——必须 5 步齐
- ❌ 答完不报"假/真"——必须第一句直接给真假

# 1 个 game tick (gt) 内的更新机制（2026-06-09 整理）

> 用户在 2026-06-09 三轮问询中暴露的"PP/NC 术语识别"+"1gt 内微时序"+"活塞 QC BUD 触发相位"问题集中沉淀。
> 之前 SKILL.md 只提了"pitfalls"段一条 _tick.txt 引用，**没结构化**这块知识，导致每次都要现查。

## 1. 核心概念对照

| 用户/社区叫法 | Wiki 原文 | 含义 |
|---|---|---|
| **PP** | P-Tick / Output Tick / Produce Tick | 红石并行线程，**奇数 gt**跑，电源组件**输出端**送信号 |
| **NC** | C-Tick / Input Tick / Consume Tick | 红石并行线程，**偶数 gt**跑，机械组件**读输入侧**改变方块状态 |
| **BUD** | Block Update Detector | 检测"邻居更新"的装置 |
| **QC** | Quasi-Connectivity | 活塞能被**正上方一格**强充能方块虚激活的特性 |
| **邻居更新** | Neighbor update / Block update | 方块状态变了，通知周围 6 方向 |
| **计划刻** | Scheduled tick | 方块主动预约未来 tick 触发（红石中继器延迟、水流） |
| **随机刻** | Random tick | 麦子/树苗/草方块/冰/雪/紫晶/熔岩引火靠抽签 |
| **红石 tick** | Redstone tick | = 2 game tick = 0.1 秒（PP+NC 一对） |

**注**：**PP/NC 是中文红石社区对 P-Tick/C-Tick 的非标准简称**，Mojang 和 Wiki 都不这么叫。**用户问"PP/NC 更新"** → **直接对到 P-Tick/C-Tick**，**别追问"PP 是什么"**。

## 2. 1 game tick 内的 6 套更新机制

来源：Wiki `_tick.txt` 完整游戏循环表

| 阶段 | 谁在跑 | 1gt 内相位 |
|---|---|---|
| **PP**（P-Tick） | 电源组件（中继器/比较器/火把/观察者）输出端送信号 | 奇数 gt，**红石并行线程** |
| **NC**（C-Tick） | 机械组件（活塞/门/灯）读输入侧 | 偶数 gt，**红石并行线程** |
| **预定方块 tick** | 中继器延迟、水流、计划命令方块 | 主游戏循环 6.6，**带优先级 -3/-2/-1** |
| **红石粉更新** | 红石粉**每 game tick**更新（不区分 P/C），视觉只在 PP 更新 | 主游戏循环+红石线程并行 |
| **随机刻** | 麦子/树苗/草方块/冰/雪/紫晶/熔岩引火/乌龟蛋 | 主游戏循环 6.10.3，每 subchunk 抽 3 个 |
| **方块实体 tick** | 漏斗/熔炉/信标/投掷器/漏斗矿车/命令方块 | 主游戏循环 6.17，**全跑完才轮到** |

**关键时序关系**（同一 gt 内确定）：
1. **6.6 预定方块 tick** 先于 **6.14 方块事件**
2. **6.10.3 随机 tick** 发生在方块事件**之前**（BUD 检不到随机刻就是这个原因）
3. **6.17 方块实体** 在普通方块 tick 后段（漏斗"投掷"会延迟到本 tick 后段）

## 3. 主游戏循环 1gt 内完整顺序

来源：Wiki `_tick.txt`

1. 重置下一个 tick 时间（如果落后 ≥2 秒）
2. 计算下一个 tick 时间
3. tick 计数 +1
4. 执行 `tick` / `load` 标签的函数
5. 每 20 tick 同步一次时间给玩家
6. **逐维度**（主世界→下界→末地→自定义）：
   - 更新世界边界
   - 推进天气循环
   - 推进昼夜循环
   - 玩家睡觉逻辑
   - 执行 `schedule` 命令的预定时任务
   - **执行预定的方块 tick**（带优先级）
   - 执行预定的流体 tick
   - 突袭逻辑
   - 跟新区块加载等级
   - 逐区块随机顺序：
     - 生物生成
     - 冰/雪 tick
     - **随机 tick**
   - 发送方块变化给玩家
   - 更新 POI
   - 卸载区块
   - **执行方块事件（block event）**
   - 末影龙战斗 tick
   - 逐非骑乘实体：检查消失/tick 实体/tick 乘客
   - **tick 方块实体**
   - 处理游戏事件
7. 发送排队的网络包，处理玩家输入
8. 每 6000 tick 自动存档
9. 跑待办任务

## 4. 活塞 QC 虚更新 = PP 还是 NC？（核心问题）

**答案：PP（P-Tick，输出阶段）**

推理路径：
1. QC 触发后，活塞进入"应该缩回"状态
2. 这个状态变化进入主游戏循环的 6.14 方块事件阶段
3. **不是**红石并行线程的 P-Tick/C-Tick 直接处理
4. 但活塞"真正缩"这个动作在**下一 P-Tick**（奇数 game tick）执行
5. 经典 BUD 利用这一点：红石块放活塞头上方 → 活塞伸出 → 红石块被推 1 tick → **虚邻居更新**发出 → **PP 同相位**红石粉+红石块就能检测到

**实战相位表**：

| QC 阶段 | 什么时候跑 | 在哪个 tick 阶段 |
|---|---|---|
| 红石块放上去/被推走 | 任意 tick | **PP**（红石粉/红石组件更新） |
| 活塞"虚邻居更新"收到 | 紧接着 | **PP**（block event in P-tick） |
| 活塞决定缩回 | 同 tick | **NC 之后**（mechanism 组件读输入） |
| 活塞头真正推动/收回 | 下一 tick | **PP**（方块状态变化发新的 block update） |

**BUD 能检的 vs 检不到的**：

| BUD 能检（PP 阶段） | BUD 检不到 |
|---|---|
| 红石粉通电/断电 | 红石火把烧毁/恢复（**NC**） |
| 红石块放置/移除 | 中继器延迟到位的 C-tick 切换 |
| 任何方块状态变化（block event） | 随机刻 |
| 活塞 QC 虚邻居更新 | 漏斗/熔炉内部工作循环 |
| 拉杆/按钮状态变化 | 实体移动 |

## 5. 实战中的 3 个"1gt 内微时序"经典坑

### 坑 1：活塞断电缩回 ≠ 立刻缩
NC 触发状态变化，但**邻居更新要等下一 P-Tick**才发出——所以"按 NC 当 tick 算"会算错一格。

### 坑 2：0-tick 脉冲只在奇数 gt 通电
红石粉能"1-tick"（0.05 秒脉冲），但中继器延时要 2-8 gt（最小也是 2 红石 tick = 4 game tick）。

### 坑 3：中继器锁存
scheduled tick 优先级 -3 **抢先于**红石组件读输入——所以中继器输入如果被邻居更新影响，可能"该变没变"。

## 6. 用户 2026-06-09 三轮对话的踩坑

### 坑 1：第一轮问"PP 和 NC 更新区别"
**症状**：用户问"PP 和 NC 更新区别是什么"
**误判**：我先答"MC 知识库没 PP/NC 分类"，**再重新搜**才反应过来 PP=output tick、NC=input tick
**根因**：SKILL.md 提了 P-Tick/C-Tick 但**没提 PP/NC 社区简称**——下次问"PP/NC"应**直接对**，**别让用户解释 PP 是什么**
**修正**：本 references 文件首段已加"PP/NC = P-Tick/C-Tick 社区简称"对照表

### 坑 2：第二轮说"不是版本更新，是方块更新"
**症状**：我把 PP/NC 答成"版本更新"
**误判**：用户的"更新"指 block update（5 种 block update 类型），不是 version update
**根因**：没主动 clarify 直接开答
**修正**：SKILL.md "Pitfalls" 段需要加"问'X 更新'时先确认是 block update / version update / tick type"——但**这条不是本场独有**，原 SKILL.md 的"MC 知识问答 6 大类问题"已覆盖

### 坑 3：第三轮说"PP/NC = 活塞 QC 虚更新"
**症状**：用户问"活塞的 QC 也就是 BUD 可以检测什么种类的更新，PP 还是 NC"
**误判**：我**没立刻对上**——QC 虚更新就是 PP 阶段触发的邻居更新
**根因**：1.16+ 经典红石话题，但 SKILL.md 之前没记
**修正**：本 references 文件第 4 节沉淀

## 7. 本地 KB 文件可用性（搜过发现空的）

**本场 2 次搜 KB 命中空文件**：
- `~/桌面/MinecraftFile/Wiki/pages/Redstone Repeater BS.txt`（0 字节）
- `~/桌面/MinecraftFile/Wiki/pages/Tutorials_Quasi-connectivity.txt`（0 字节）
- `~/桌面/MinecraftFile/Wiki/pages/Tutorials Block update detector.txt`（0 字节）
- `~/桌面/MinecraftFile/Wiki/pages/Quasi-connectivity.txt`（REDIRECT 41 字节）

**绕路**：
1. `Piston.txt` 第 91-102 行直接有"quasi-connectivity"完整定义（"this property is called quasi-connectivity and can be used to make a BUD switch"）
2. `_tick.txt` 完整游戏循环顺序
3. `Tutorial_Piston uses.txt` 提了 Bedrock 删了 QC、改用 observer

**SKILL.md "Pitfalls" 段要加**：搜红石/quasi-connectivity 主题时，**优先查 Piston.txt / _tick.txt / Tutorial_Piston uses.txt**，**别去 Piston BS.txt / Quasi-connectivity.txt / Tutorials_* 找**（空文件或纯 REDIRECT）。

## 8. 知识来源 & 时效

- Wiki 源：`_tick.txt`（完整 1gt 顺序）、`Piston.txt` L91-102（QC + BUD 关系）、`Redstone Repeater.txt` L102-104（信号延迟与 scheduled tick）、`Template_Navbox redstone.txt`（导航）
- 26.2 KB 验证：Java 26.2 仍保持 20 gt/s + 1 红石 tick = 2 game tick
- 1.21.5 群体仇恨修复：影响 6.16 实体 tick 与 6.6 计划 tick 的相位（已记入 `release-mechanics-1.21-26.2.md`）

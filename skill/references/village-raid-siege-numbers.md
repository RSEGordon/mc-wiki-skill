# Minecraft 村庄 / Raid / Siege 数值速查（26.1.2 源码 + minecraft.wiki 确认）

源：26.1.2 反编译源码（Raid.java / VillageSiege.java / 各类 GOI/POI 相关）+ minecraft.wiki Mob_spawning

## 村庄相关数值

| 项 | 数值 | 源码/参考 |
|---|---|---|
| 村庄判定范围 | 中心 ± ~32-64 格 | POI 几何中心 + 半径 |
| 铁傀儡召唤半径 | **17×13×17**（以村民为中心，水平 8 + 垂直 6）| Villager.trySpawnGolem() |
| 村民寻找铁傀儡范围 | **16 格**半径 | wiki 文档 |
| 村民互相"八卦"距离 | **10 格** | wiki 文档 |
| 铁傀儡数量上限 | **100 个**（= 村庄人口 × 0.1）| 源码 |
| 铁傀儡召唤最少村民数 | **3 个** | 源码 |
| 铁傀儡召唤冷却 | 村民最近 5 分钟内未召唤过 | 源码 |
| Panic 状态 | 村民最近 30 秒内未与其他村民 gossip | 源码 |

## Raid（袭击）数值

| 项 | 数值 | 源码 |
|---|---|---|
| Raid 触发延迟 | **30 秒**（持 Bad Omen 进入村庄）| wiki |
| Raid 波次间冷却 | **300 ticks = 15 秒** | `Raid.java` L129: `raidCooldownTicks = 300` |
| Raid 波次数 | 1-6 波（取决于 omen 级别 I-V）| wiki |
| 不祥之瓶级别 | I-V 级（击杀袭击队长掉落）| wiki |
| Omen > 1 | 多 1 波 + 掠夺者/卫道士附魔增强 | wiki |
| Hero of the Village 等级 | = omen 级别 | wiki |

## Zombie Siege（丧尸增援）数值

| 项 | 数值 | 源码 |
|---|---|---|
| Siege 触发时机 | `level.isBrightOutside() = false`（仅夜晚/地下）| `VillageSiege.java` L36 |
| 触发概率 | 每个游戏刻 **10%**（`nextInt(10) == 0`）| L39 |
| Siege 起始距离 | **32 格**（距村庄中心）| L78-80: `cos(angle) * 32.0F` |
| 每次生成数 | **20 个僵尸** | L83: `zombiesToSpawn = 20` |
| 生成节奏 | 每 tick 1 个 | L55-57: `zombiesToSpawn--` |
| 不能生成的种类 | Zombie villagers、Husks、Drowned、Zombie horses、Camel husks | wiki |
| Siege 期间忽略 | 光照等级、玩家距离、其他 mob、刷怪上限 | wiki |

## 刷怪机制数值

| 项 | 数值 | 源码/参考 |
|---|---|---|
| 刷怪分类数 | **7 类**（monster / creature / waterCreature / undergroundWaterCreature / axolotls / waterAmbient / ambient）| `MobCategory.java` |
| 主动刷怪频率 | 大多数 mob 每游戏刻（1/20 秒）1 次 | `NaturalSpawner.java` |
| 被动刷怪频率 | 每 400 刻（20 秒）1 次 | wiki |
| 刷怪范围 | **128 球**（以玩家为中心，水平 128 格 chunk 内）| wiki |
| 敌对 mob 消失距离 | 距最近玩家 > 128 格 | wiki |
| Mob cap (Java) | monster 70+、creature 10、waterCreature 10、undergroundWaterCreature 5、axolotls 5、waterAmbient 20、ambient 15 | wiki |
| 区块生成 creature 概率 | 恶地 0.03、冰刺平原/雪原 0.07、其他 0.1 | wiki |

## 掠夺者（Pillager）数值

| 项 | 数值 |
|---|---|
| 掠夺者小队规模 | 4-5 人 |
| 掠夺者生成距离 | 距村庄中心 32-48 格 |
| 掠夺者攻击范围 | 16 格 |
| 掠夺者追猎距离 | ~64 格 |
| 掠夺者恐吓范围 | 16 格（村民恐慌半径）|

## 不熟/补充的题（用户问的"老袭击"包含哪些）

- 老袭击 = Raid 机制（前 1.18 命名）
- 老袭击触发条件：玩家持 Bad Omen 进入村庄
- 老袭击波次：1-6 波（与 Omen 级别对应）
- 老袭击攻击者：掠夺者 illager 系
- 攻击者类型：普通（掠夺者）/中后期（卫道士、唤魔者、恼鬼、女巫）/第 5+ 波（劫掠兽）

## 来源链接

- 26.1.2 源码路径：`/home/rsegordon/桌面/MinecraftFile/src_26.1.2/`
  - `net/minecraft/world/entity/raid/Raid.java`
  - `net/minecraft/world/entity/ai/village/VillageSiege.java`
  - `net/minecraft/world/entity/ai/village/PoiManager.java`
  - `net/minecraft/world/entity/npc/villager/Villager.java`
- minecraft.wiki: <https://minecraft.wiki/w/Mob_spawning>
- minecraft.wiki: <https://minecraft.wiki/w/Raid_(event)>
- 红石电路 wiki: <https://redstone.fandom.com/zh/wiki/>

## 沉淀日期

2026-06-24 老板答生电专项题时整理。原 KB 仅含"刷怪笼/村民/铁傀儡"零散信息，无 Raid/Siege 完整数值表。

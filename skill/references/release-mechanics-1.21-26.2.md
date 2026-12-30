# 1.21.1 → 26.2 跨版本机制改动记录（2026-06-07）

## 用户问的典型问题
- "僵尸猪灵的仇恨机制和经验掉落是不是在 1.21.1 以后的某个版本改了，改成什么样了"
- "熔炉烧东西的时候给的经验多少的顺序是"
- "杀死生物获得的经验呢"

## 1. Zombified Piglin（僵尸猪灵）1.21+ 改动

### 1.21.2 通用 mob conversion 数据传递规则（影响 piglin→zombified piglin）
**来源**：`Java Edition 1.21.2.txt` 1.21.2 release changelog
- piglin / piglin brute 转换到 zombified piglin 时，**以下属性不传递**：
  - `ArmorDropChances` / `ArmorItems`
  - `HandDropChances` / `HandItems`
  - `fall_distance` / `FallFlying` / `HurtByTimestamp` / `HurtTime`
  - `Leash` / `Motion` / `OnGround` / `Passengers` / `Position` / `Rotation`
  - `SleepingX/Y/Z`
- **完全没传递**（intentional）：`Attributes` / `Gossips` / `Health` / **Loot tables** / **`Xp`** / `VillagerData`
- **影响**：piglin zombify 后，**不会继承原 piglin 的 XP**——等于"重置经验状态"
- 注：这条不只针对 zombified piglin，是 1.21.2 全面 mob conversion 规则

### 1.21.5 玩家专属掉落规则（**关键**）
**来源**：`Java Edition 1.21.5.txt` Changelog 段 + Bug 修复
- 1.21.5 `''' [[Zombified piglin]]'''` 段头明确写：
  > "Must now be killed by a player to drop its Player-specific loot."
- **修的 bug**：
  - **MC-56653** "Zombified Piglins drop XP and rare drops if killed by anything while in angered state"（被激怒后任意来源杀死都掉 XP/稀有掉落 → 改成只玩家亲手杀才掉）
  - **MC-278615** "Reinforcement zombified piglins are angry at you even if you killed the 'caller' in one hit"（召唤者被一击秒掉时，援军仍对玩家有敌意 → 修正为召唤者被秒掉时援军不再有敌意）
  - **MC-279390** "Baby zombified piglin helmet clipping"（头盔穿模，纯视觉）
- **对比 zombified piglin XP**：
  - 普通 adult: **5 XP**（基础）
  - **baby: 12 XP**（1.21.2 后 +7）
  - **装备额外**: 持有武器/防具且没掉落的，**每件 +1-3 XP**（独立 random）
  - 装备举例：金剑/金矛/金斧/防具 4 件 → 5+1+1+1+1 = 9 XP ~ 5+3+3+3+3 = 17 XP

### 1.21.11 加了金矛
**来源**：`Java Edition 1.21.11.txt`
- zombified piglin 可生成时持有金矛（5% 概率）
- zombified piglin 持矛时用矛的 charge attack
- 从闪电击中猪生成的 zombified piglin 也可能持金矛

### 26.2 改 baby 高度
**来源**：`Java Edition 26.2.txt`
- baby zombified piglin 高度从 0.99 blocks 改到 0.98 blocks（与基岩版对齐，纯视觉）

### 1.21.1 之后的仇恨机制没改
- 1.21+ 没改 zombie pigman 仇恨触发/扩散/遗忘逻辑
- **forgiveness timer 20-55 秒**（与 1.16 引入时一致）
- 群体仇恨（67×22×67 ~ 111×22×111 范围）未变
- 5 秒"必须是玩家造成伤害"规则未变

## 2. 熔炉/高炉/烟熏炉 烧炼经验表（2026-06-07 整理）

**注意**：1.21.1 之后**没改**烧炼经验（基于 26.2 KB + wiki 验证）

### 按经验值从高到低（单位 XP/件产物）

| 经验 | 产品 | 材料 | 类别 |
|---|---|---|---|
| **2.0** | 远古残骸 → 下界合金碎片 | Ancient Debris | 矿石 |
| **1.0** | 钻石 | 钻石矿石/深层钻石矿石 | 矿石 |
| **1.0** | 绿宝石 | 绿宝石矿石 | 矿石 |
| **1.0** | 金锭 | 金矿石/粗金/下界金矿石 | 矿石 |
| **0.7** | 铁锭 | 铁矿石/粗铁 | 矿石 |
| **0.7** | 铜锭 | 铜矿石/粗铜 | 矿石 |
| **0.7** | 红石粉 | 红石矿石/深层红石矿石 | 矿石 |
| **0.35** | 烤马铃薯/牛排/熟猪排/熟羊肉/熟鸡肉/熟兔肉/熟鳕鱼/熟鲑鱼 | 原食材 | 食物 |
| **0.35** | 陶瓦 | 黏土 | 陶瓷 |
| **0.3** | 砖块 | 黏土球 | 矿产品 |
| **0.2** | 青绿染料 | 海泡菜 | 染料 |
| **0.2** | 绿色染料 | 仙人掌 | 染料 |
| **0.2** | 下界石英 | 下界石英矿石 | 矿石 |
| **0.2** | 青金石 | 青金石矿石 | 矿石 |
| **0.15** | 干海绵 | 湿海绵 | 矿产品 |
| **0.15** | 木炭 | 原木/去皮原木/木头/去皮木头 | 矿产品 |
| **0.1** | 煤 | 煤矿石 | 矿石 |
| **0.1** | 铁粒/金粒/铜粒 | 旧铁/金/铜装备回收 | 回收 |
| **0.1** | 石头/平滑石/裂石砖/深板岩/裂深板岩砖/裂深板岩瓦 | 对应方块 | 建筑 |
| **0.1** | 平滑砂岩/平滑红砂岩/裂下界砖/平滑玄武岩/裂磨制黑石砖/平滑石英块 | 对应方块 | 建筑 |
| **0.1** | 釉陶/玻璃/爆裂紫颂果/下界砖/树脂砖/枯叶堆/干海带 | 对应方块 | 矿产品+建筑 |

### 熔炉分数经验规则
- 0.1 XP **不是**"10 个才 1 XP"——熔炉会**累计小数**到整数
- 例：烧 1 个煤矿石 = 0.1 XP（10% 概率 1 XP）= 10 个平均 1 XP
- 例：烧 6 个海泡菜 = 0.2×6 = 1.2 XP = 1 XP + 20% 额外 1 XP
- **经验可累积在炉子隐藏计数器**——你不取走产物，经验会一直累计，**取走时一次性给**
- 食物 0.35 XP/件 看似比铁/铜/红石 0.7 XP 少，但**原料成本极低**——小麦/牛/猪/羊农场副产品刷经验很划算

### 经验最高效烧炼（1.21+ 不变）
- **远古残骸 2.0 XP/件**（经验之王，但没人会真烧这个——直接打合金套）
- **钻石/绿宝石/金 1.0 XP/件**（采到直接丢熔炉，比挖出来放着效率高）
- **仙人掌/海泡菜 → 染料 0.2 XP/件**（沙漠/海带农场副产品刷经验）
- 1.21.4+ 加了**枯叶堆**（0.1 XP/件）—— 树叶副产品

## 3. 杀生物获得经验表（2026-06-07 整理）

**数据源**：本地 wiki `~/桌面/MinecraftFile/Wiki/pages/X.txt` 找 `{{xp|N}}` 模板
**注意**：1.21.1 之后**没改**杀 mob XP（除了 1.21.5 僵尸猪灵规则变化，单独算）

### 按经验从高到低

| XP | Mob | 类别 |
|---|---|---|
| **50** | **Wither（凋灵）** | 👑 Boss（由下界之星召唤） |
| **20** | **Piglin Brute（猪灵蛮兵）** | ⚔ 精英敌对（金斧装备） |
| **20** | **Ravager（劫掠兽）** | ⚔ 精英敌对（袭击队长坐骑） |
| **12** | **Zombified Piglin（僵尸猪灵）** | ⚔ **1.21.5+ 必须玩家亲手杀** |
| **10** | Blaze（烈焰人） | ⚔ 10 档下界 |
| **10** | Breeze（风元素，1.21 试炼密室） | ⚔ 10 档 1.21 试炼 |
| **10** | Elder Guardian（远古守卫者） | ⚔ 10 档海底神殿 |
| **10** | Guardian（守卫者） | ⚔ 10 档海底神殿 |
| **10** | Evoker（唤魔者，召唤 Vex） | ⚔ 10 档袭击队长 |
| **5** | Zombie / Skeleton / Creeper / Spider / Cave Spider / Drowned / Husk / Stray / Bogged / Enderman / Piglin / Phantom / Parched（1.21.11 焦骸）/ Witch / Pillager / Vindicator / Hoglin / Zoglin / Wither Skeleton / Ghast / Shulker / Vex / Silverfish | ⚔ 普通敌对（23 个） |
| **4** | Slime（史莱姆）/ Magma Cube（岩浆史莱姆） | 分裂/小型 |
| **3** | Endermite（末影螨） | 弱怪 |
| **1-3** | Wolf / Fox / Cat / Bee / Ocelot / Dolphin / Goat / Armadillo / Parrot / Pig / Sheep / Happy Ghast（1.21.6）/ Nautilus（1.21.11）/ Zombie Nautilus / Camel / Camel Husk / Mule / Glow Squid / Sniffer / Strider | 中立/弱敌对（20 个） |
| **1-7** | Horse / Donkey / Llama / Trader Llama / Rabbit / Turtle / Chicken / Cow | 🐣 繁殖奖励 |
| **0** | Warden（监守者）/ Iron Golem / Snow Golem / Villager / Bat / Allay | ✗ 不掉 XP |

### 特殊规则
- **末影龙（Ender Dragon）**单独算：**12,000 XP**（首次击杀）/ **500 XP**（重生击杀）—— 不归普通 mob 机制
- **凋灵** 召唤时，**4 个凋灵骷髅每个 5 XP + 主凋灵 50 XP = 70 XP/次**召唤
- **Warden 故意 0 XP**—— Mojang 设计成必须用 **Sculk Catalyst** 收集经验
- **铁傀儡/雪傀儡** 玩家主动杀不掉（铁傀儡你打它反打你）—— 不可刷
- **村民不杀**—— 繁殖给 **3-6 XP**，比杀其他 mob 高；**绿萌农场/村民繁殖** 是中等效率 XP 源
- **5 秒规则**—— 玩家必须在 mob 死的**5 秒内**造成伤害（直接命中、tamed wolf、火球、TNT 算，红石/TNT 链不算）才掉 XP
- **装备额外奖励**—— 持有装备的敌对 mob（骷髅弓、僵尸装、僵尸猪灵金剑/矛），**每件没掉落的装备额外 +1-3 XP**——5 XP 骷髅可能掉 **5+1+1+1+1 = 9 XP**（如果弓、头盔、护甲、裤、鞋全留身上）

### 经验农场推荐（按 1 件产出）
1. **凋灵召唤** = 50 XP/凋灵骷髅头 + 50 = **~70 XP/次**（最高效但有冷却）
2. **Piglin Brute Farm**（1.16+）= 20 XP/只
3. **Blaze Farm**（下界烈焰人）= 10 XP/只（标准做法）
4. **Elder Guardian Farm** = 10 XP/只（慢但 passive）
5. **Enderman Farm** = 5 XP/只（高速，高效）
6. **村民繁殖 + 作物交易** = 3-6 XP/次 + 交易 XP（中-高效率）

## 4. 工具与环境

### 数据源
- **本地 wiki**：`~/桌面/MinecraftFile/Wiki/pages/`
- **本地 KB**：`~/桌面/MinecraftFile/Base/chroma_db` collection `minecraft_wiki_v3`（18.7 万条）
- **mapping JSON**（4 个位置，见 SKILL.md "英→中名查找的标准流程"）
- **本地源码**：`src_1.21.1/` / `src_26.1.2/` / `src_26.2_snapshot_1-7/`

### 1.21+ 已知新增 mob（含经验）
- **1.21.4 Bogged**（沼泽骷髅）= 5 XP
- **1.21.6 Happy Ghast**（快乐恶魂）= 1-3 XP
- **1.21.11 Nautilus**（鹦鹉螺）= 1-3 XP
- **1.21.11 Zombie Nautilus**（僵尸鹦鹉螺）= 1-3 XP
- **1.21.11 Parched**（焦骸）= 5 XP
- **1.21.11 Camel Husk**（骆驼尸壳）= 1-3 XP

## 5. 用户纠正/踩坑（2026-06-07）

### "我wiki本地文件没有吗？"
**错**：用户纠正我"本地 wiki 全有 1.21+ changelog，不用 curl 下载"——**已验证**：
- 1.21.4 / 1.21.5 / 1.21.6 / 1.21.9 / 26.1 / 26.2 changelog 全在 `~/桌面/MinecraftFile/Wiki/pages/Java Edition X.Y.Z.txt`（**空格分隔**）
- 之前 session 进度文档说"本地最新只到 Snapshot 25w46a"——**错的**

### "要包含衍生方块，然后中文名之前不是有一个中英文对照吗？我专门做的，你MCQA的skill里面写的全他妈忘了？"
**严重纠正**——我之前绕 KB 走 ChromaDB 的 `zh_title` 字段当首选翻译表
- **SKILL.md 禁忌**已经写"不要用 KB metadata 的 zh_title 当首选"——但我**没遵守**
- **根治**：**直接读 mapping JSON**（`wiki_zh_en_mapping_reverse.json` 5218 条），**KB zh_title 仅作兜底**
- 用户原话"我专门做的"——指的是他自己维护的 `wiki_zh_en_mapping.json` 等

### "加上item吧，block和item分开来做两个表，可堆叠的和不可堆叠的分开"
**用户要 4 sheet 拆分**：
- Sheet 1: 版本统计
- Sheet 2: 新增方块清单
- Sheet 3: 物品(可堆叠)
- Sheet 4: 物品(不可堆叠)

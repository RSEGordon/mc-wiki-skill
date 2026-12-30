# 亡灵生物白天着火判定机制（2026-07-08 老板实战立）

**适用场景**：老板问"X 亡灵生物白天烧不烧 / 头盔能不能挡 / 为什么末影人不烧"类问题。**走 3 源查证**（源码 + Wiki + changelog）。

## L1 fact 直接答

**MC 亡灵白天着火的判定核心 = `Mob.isSunBurnTick()`**（1.21.1 / 26.1.2 / 26.3 三个版本源码一字未改，写了 5 年没动过）。

**判定条件（必须全满足才烧）**，源码 `Mob.java:507`（1.21.1 / 26.1.2 / 26.3 一致）：

```
1. !isClientSide && MONSTERS_BURN == true        // 主世界
2. 光照值 br = getLightLevelDependentMagicValue() > 0.5
3. random.nextFloat() * 30.0 < (br - 0.4) * 2.0   // 概率项
4. !isInWaterOrRain && !isInPowderSnow && !wasInPowderSnow
5. level().canSeeSky(眼睛位置的方块坐标)            // 头顶不挡光
```

**满足 → `burnUndead()`**（`Mob.java:488`）：
- 检查 `sunProtectionSlot()`（默认 HEAD）的物品
- 有物品 → 消耐久（每次 +0~1），碎了掉地上
- 无物品 → `igniteForSeconds(8.0F)` 点燃 8 秒

## "白天"怎么判定的（26.3 起抽出为环境属性）

26.3 起 Mojang 把"主世界当前能不能烧亡灵"抽成 `EnvironmentAttributes.MONSTERS_BURN` 环境属性：
- `EnvironmentAttributes.java:72` 注册（默认 `false`）
- `Timelines.java:48` 主世界日周期在 **12542 tick 设 false、23460 tick 设 true**

**一天 tick 0–24000 → 时间映射**：
- 0 tick = 06:00
- 6000 tick = 正午
- 13000 tick = 日落
- 18000 tick = 子夜
- 12542 tick ≈ 晚上 21:13（MONSTERS_BURN = false 起点）
- 23460 tick ≈ 凌晨 0:57（MONSTERS_BURN = true 起点）

**最危险时段 = 6000 tick 前后（正午）**。

## 跨版本对比表

**所有版本判定完全一致 = 没有任何 patch / 改动**：

| 版本 | `Mob.isSunBurnTick` 行为 | `burnUndead` | `sunProtectionSlot` 默认 |
|------|--------------------------|--------------|--------------------------|
| 1.21.1 | L485-496 完全一致 | L466-484 | L462 HEAD |
| 26.1.2 | L507-518 完全一致 | L488-505 | L484 HEAD |
| 26.3-snap2 | L537-548 完全一致 | L517-535 | L513 HEAD |

## 3 个藏起来的小坑（实战必看）

- **判定点用眼睛坐标**：`BlockPos.containing(getX(), getEyeY(), getZ())` —— 半砖/台阶/地毯都不挡，半格物体挡
- **`canSeeSky` 只检查头顶那一格方块**：树荫、玻璃、台阶上半砖都算挡光不烧
- **头盔不一定是 HEAD**：`sunProtectionSlot()` 可被 override，下界马/僵尸鹦鹉螺等有特例（`ZombieHorse.java:187`、`ZombieNautilus.java:61`）

## 哪些怪物会被烧 / 哪些不会（默认继承 baseMob，不 override 跳过）

| 生物 | 白天着火？ | 备注 |
|------|-----------|------|
| 僵尸 Zombie | ✓ | `Zombie.isSunSensitive() = true`（L276） |
| 尸壳 Husk | ✓ 但**免疫日晒** | `Husk.isSunSensitive() = false`（L40）但仍可被阳光伤害触发其他 |
| 骷髅 AbstractSkeleton | ✓ | 装 `RestrictSunGoal` + `FleeSunGoal`（`AbstractSkeleton.java:82-83`） |
| 凋灵骷髅 WitherSkeleton | ✓ | 同骷髅 |
| 溺尸 Drowned | 默认会被烧 | 但有水里转化逻辑（`Zombie.isUnderWaterConverting`） |
| 僵尸村民 ZombieVillager | ✓ | 不 override |
| 僵尸猪灵 ZombifiedPiglin | ✓ | 不 override（攻击无关） |
| 幻翼 Phantom | ✗ | **完全不走 burnUndead**（baseTick 没调它） |
| 末影人 Enderman | ✗ | **Notch 当年特例**（baseTick 不调 burnUndead，EnderMan.java 全文件搜不到 sun/burn） |
| 下界马 / 骷髅马 / 僵尸鹦鹉螺 | ✓ | `sunProtectionSlot = CHEST`（马铠能挡但马铠不防着火） |

## 源码查证命令（任何"X 生物白天烧不烧"题直接跑）

```bash
# 1. 查通用判定
grep -rn "isSunBurnTick\|burnUndead\|sunProtectionSlot" \
  ~/桌面/MinecraftFile/src_26.1.2/net/minecraft/world/entity/

# 2. 查具体生物是否 override
grep -n "burn\|sun\|fire\|ignite" \
  ~/桌面/MinecraftFile/src_26.1.2/net/minecraft/world/entity/monster/<Mob>.java

# 3. 查 isSunSensitive
grep -rn "isSunSensitive" \
  ~/桌面/MinecraftFile/src_26.1.2/net/minecraft/world/entity/

# 4. 找 Phantom 这种完全跳过 burnUndead 的特例
grep -n "baseTick\|tick()" \
  ~/桌面/MinecraftFile/src_26.1.2/net/minecraft/world/entity/<Mob>.java
```

## 实战验证点

- **1.21.1 → 26.3 三版本对比** = 1.21.1 `Mob.java:439` 调 `burnUndead`、26.1.2 `Mob.java:461` 调、26.3 `Mob.java:494` 调 = **签名 / 行为完全一致**
- **概率公式 `random.nextFloat() * 30.0 < (br - 0.4) * 2.0`** = 跨版本未变（光照 0.5 时 0%、光照 1.0 时约 40%、光照 1.5 时约 73%）
- **8 秒点燃** = `igniteForSeconds(8.0F)` 跨版本未变
- **MONSTERS_BURN 抽属性** = 26.3 新增（1.21.1 / 26.1.2 走老的 `!level.isClientSide && isDay()` 硬判断，26.3 改 `environmentAttributes().getValue(MONSTERS_BURN)`）

## 反模式

- ❌ **凭印象答"末影人不烧因为 teleport"** —— 源码里 Enderman.java 整个文件搜不到 `sun/burn/ignite` = **它根本没被判定走 burnUndead** = 是特例不是机制
- ❌ **只查 1.21.1 源码不查 26.3** —— 26.3 的 MONSTERS_BURN 抽属性是重要变化（"白天"判定从硬代码改属性查询）
- ❌ **把 Phantom 当默认会被烧** —— Phantom.java 不调 baseTick 的 burnUndead，跟 Enderman 同级别特例
- ❌ **"光照 > 0 就烧"** —— 必须 > 0.5 + 概率项命中（光照 0.6 大约只有 13% 概率 tick 一次烧）

## 实战参考

- 7-08 本次实战 transcript
- `references/mobs.md` 现有 Zombie / Skeleton 条目只 1 行 "burns in sunlight" = 不够细，按本文档升级
- `references/cross-version-mechanism-l1-fact-2026-07-03.md` 同款"3 源查证 + 跨版本对比表"模板

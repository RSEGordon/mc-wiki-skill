# Sulfur Cube — Archetype & Mechanics Reference

>硫方怪，Minecraft 1.21+ Chaotic Trials 更新中加入的生物，位于硫磺洞穴（Sulfur Caves）。  
>本页为 archetype 原型表及关键机制，供快速查询。

---

## 基本信息

- **生成**：仅在硫磺洞穴（亮度 ≤ 0）
- **大硫方怪**：8 HP（JE）、9 HP（BE）
- **小硫方怪**：4 HP
- **特性**：可吸收方块获得不同物理特性；死亡后分裂成 2 只小硫方怪
- **小硫方怪**：20 分钟长大，可用黏液球加速、金蒲公英暂停；走远会消失（despawn）

---

## 原型表（Archetypes）

| 原型 | Bounciness | 代表方块 | 特性 |
|------|-----------|----------|------|
| **Bouncy** | 0.9 | **木板、竹子、原木、木头、去皮木头**、Block of Bamboo、Block of Stripped Bamboo、Block of Resin（BE）‌、Resin Bricks（BE）‌、Chiseled Resin Bricks（BE）‌ | 最弹（常规弹跳感） |
| Slow Bouncy | 1.8 | 石头系方块（石头、深层岩石、磨制石头等） | 弹得慢但跳得高，漂浮感强 |
| Regular (Football) | 0.3 | 土系方块、混凝土、紫水晶块、deepslate bricks、prismarine bricks | 普通弹跳 |
| Fast Flat (Golf Ball) | 0.2 | 珊瑚块、海绵、湿海绵、干海带块、苔藓块、Block of Resin（JE）‌、Resin Bricks（JE）‌、南瓜、西瓜、干草块、发光地衣、史莱姆块（BE）‌、蜂蜜块（BE）‌ | 弹得少但滑得更远 |
| Fast Sliding (Hockey Puck) | 0.0 | 蓝冰、浮冰、雪块、冰（BE）‌ | 不弹，只能滑 |
| High Resistance | — | 灵魂沙、灵魂土 | 极难推动，不弹 |
| Hot | — | 熔岩块 | 接触时造成火焰伤害（类似熔岩块特性） |
| Sticky | — | 蜜蜂窝 | 黏住，完全不弹 |
| Explosive | 0.3 | TNT | 可点燃爆炸 |

---

## 关键陷阱

1. **别把 Slow Bouncy 的 1.8 和 Bouncy 的 0.9 搞反**——1.8 是"慢弹但超高"，不是"最弹"。实际弹跳效果最猛的是 Bouncy 原型（木板类，0.9）
2. **JE 和 BE edition 差异**：Resin 系列方块在 JE 和 BE 间归属原型不同（BE→Bouncy，JE→Fast Flat；反过来史莱姆块 JE 有 BE 没有）
3. **小硫方怪会 despawn**：离开后消失，想保留必须装桶带走
4. **Peaceful 难度下不会生成**：虽然是被动生物，但占用敌对生物生成上限

---

## 快速问答

- **最弹的方块**：木板类（Bouncy，0.9）——弹得最高最猛
- **最滑的方块**：蓝冰/浮冰（Fast Sliding，0.0 弹力）
- **最黏的方块**：蜜蜂窝（Sticky）
- **长大时间**：20 分钟（喂黏液球可加速，喂金蒲公英可暂停）
- **死亡分裂**：大硫方怪死亡 → 2 只小硫方怪
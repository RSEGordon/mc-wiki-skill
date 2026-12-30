# Minecraft Mob Reference (Java Edition 1.21.x — verified against 26.1.2 source)

---

## Spawning Rules (General)

- **Hostile mobs**: light level ≤ 0 (1.18+; was ≤ 7 before)
- **Spawn check**: each game tick randomly selects chunks and attempts spawning
- **Player distance limits**: no spawns within 24 blocks; entities despawn beyond 128 blocks (exceptions: named or leashed mobs)
- **Mob cap (per-category, scaled to spawning region)**:
  - Java source (26.1.2): `maxMobCount = mobCategory.getMaxInstancesPerChunk() * spawnableChunkCount / NaturalSpawner.MAGIC_NUMBER` where `MAGIC_NUMBER = 17² = 289`
  - Source: `net/minecraft/world/level/NaturalSpawner.java:541`
  - Default category caps (from `net/minecraft/world/entity/MobCategory.java`):
    | Category | Cap | Friendly? | Persistent? |
    |---|---|---|---|
    | MONSTER | 70 | no | no |
    | CREATURE (animals) | 10 | yes | yes |
    | AMBIENT (bats) | 15 | yes | no |
    | AXOLOTLS | 5 | yes | no |
    | UNDERGROUND_WATER_CREATURE | 5 | yes | no |
    | WATER_CREATURE | 5 | yes | no |
    | WATER_AMBIENT | 20 | yes | no |
    | MISC | -1 | yes | yes |
  - The singleplayer "10 creatures" intuition = `10 × spawnableChunkCount / 289`. The literal 10 only happens when spawnableChunkCount = 289 (entire 17×17 around the player is spawn-eligible — full desert empty domain, etc.)
  - Realistic single-player activity (~200 eligible chunks) → CREATURE cap ≈ 10 × 200 / 289 = 6.92 ≈ **6**, not 10
  - Cap check: `canSpawnForCategoryGlobal` (region-wide) + `canSpawnForCategoryLocal` (per chunk). Either failing = skip that category this cycle

## Spawning Cadence (per mob category)

Source: `net/minecraft/server/level/ServerChunkCache.java:387-389`

- **Most categories** (Monster / Ambient / Axolotls / Water*) = spawn cycle **once per game tick** (20 attempts/sec theoretical)
- **Persistent/friendly categories** (CREATURE / WATER_AMBIENT / etc.) = gated by `spawnPersistent = level.getGameTime() % 400L == 0L` → spawn cycle **once every 400 ticks = every 20 seconds**
- Implication for hostile vs passive: 20× frequency ratio just on cadence; combined with cap ratio (70 vs 10) = ~140× density ratio

## Pack Mechanics (the "整窝刷" property)

Source: Wiki §Mob Spawning, `Mob spawning.txt:520` and Biomes JSON

- Per spawn-eligible chunk per cycle, **maximum 3 pack spawn attempts per mob category**
- Each attempt:
  - Picks a random center in the chunk
  - Picks 1 biome-eligible species (weighted: rabbit desert = 12, camel desert = 1, etc.)
  - Tries minCount..maxCount mobs of that species, offset ±5 triangular on X/Z
  - Fails as a whole (0 mobs) on bad placement or local cap overflow
- Pack sizes per mob come from biome JSON, e.g. `desert.json`:
  - `minecraft:rabbit minCount=2 maxCount=3 weight=12`
  - `minecraft:camel minCount=1 maxCount=1 weight=1`
- **Pack size is an integer in `{minCount..maxCount}`** — a chunk cannot contribute half a pack
- 85% of attempts spawn within 5 blocks of the pack center, 99% within 10 blocks

## Drop Mechanics (the "isBaby 0 掉落" property)

Source: `net/minecraft/world/entity/LivingEntity.java:574` + `:570`

- `shouldDropLoot(level)` = `!isBaby() && gameRule.MOB_DROPS`
- `shouldDropExperience()` = `!isBaby()`
- **Baby mobs drop 0 loot AND 0 XP** at death — must be filtered before any per-mob drop-rate calculation
- Rabbit baby probability (Wiki §Spawn Egg): **25% chance to spawn as a baby**
- Therefore: adult fraction = 75%, baby fraction = 25%; only the adult count contributes to drop math
- Looting rates (Looting III rabbit): hide 0-4 (mean 2.5), meat 0-3 (mean 2.0), rabbit's foot 10% + 3% × level = 19%

## Efficiency / Throughput Calculation Recipe

When the user asks "how much per hour" or "theoretical efficiency":

1. **Map the cap to a real value** — `cap = 10 × spawnableChunkCount / 289` for singleplayer CREATURE. Don't assume 10 if you haven't checked spawnableChunkCount. For empty / purpose-built domains full of one biome it can be exactly 10; for typical gameplay it's around 6-9.
2. **Compute the per-cycle ceiling** — `perCycleMobs = min(cap, eligibleChunks × packAttempts × packSpawnProb × meanPackSize)` where:
   - packAttempts = 3
   - packSpawnProb = the biome's `creature_spawn_probability` (desert = 0.1 default; snowy/ice biomes = 0.07 explicit)
   - meanPackSize = (minCount + maxCount) / 2 from the biome JSON
3. **Apply the per-cycle duration** — for CREATURE categories, cycle length = 400 ticks = 20 seconds, i.e. 180 cycles/hour
4. **Multiply by adult rate** — `adultFraction = 1 - babyProbability` (rabbit = 0.75). Drop math uses adult count only.
5. **Apply per-adult drops** — multiply by per-rabbit mean drops at the user's Looting level
6. **State the mechanism sources** in the report so the user can verify: "globalCap formula from NaturalSpawner.java:541, pack attempts + pack size from Wiki §Mob Spawning, baby drop rule from LivingEntity.java:574"

## Common Hostile Mobs

### Zombie
- Spawns: light level ≤ 0, all land biomes
- Health: 20
- Attack: melee; may spawn reinforcements on Hard difficulty
- **Drops**: rotten flesh (0–2), iron ingot (rare), carrot/potato (rare), iron equipment (rare)
- **Special**: burns in sunlight; zombie villagers can be cured (weakness potion + golden apple)

### Skeleton
- Health: 20
- Attack: bow (keeps distance), maintains optimal range while moving
- **Drops**: arrows (0–2), bones (0–2), skeleton skull (rare / creeper explosion kill)
- **Special**: burns in sunlight; flees when attacked by wolves

### Creeper
- Health: 20
- Attack: detonates when close (1.5s countdown; hitting interrupts)
- **Drops**: gunpowder (0–2); drops a music disc if killed by a skeleton
- **Special**: does not burn in sunlight; scared by cats; struck by lightning becomes charged creeper (2× explosion power)

### Spider
- Health: 16
- Attack: passive during daytime (unless provoked); hostile at light level ≤ 11
- **Drops**: spider eye (0–1, Bane of Arthropods effective), string (0–2)

### Enderman
- Health: 40, 2.9 blocks tall
- Attack: triggered by direct eye contact; teleports and pursues; high melee damage
- Weakness: damaged by water/rain; carved pumpkin helmet prevents aggro from eye contact
- **Drops**: ender pearl (0–1)
- **Special**: randomly picks up and places blocks; teleports to dodge projectiles

### Blaze
- Spawns only in Nether fortresses (from spawners)
- Health: 20, flying
- Attack: launches 3 fireballs (burst fire)
- **Drops**: blaze rod (0–1, Looting bonus) — essential for brewing stands
- Weakness: snowball damage (−3 HP/hit); water damage

### Witch
- Health: 26
- Attack: throws potions (damage/slowness/poison/weakness)
- Defense: drinks healing/regeneration/speed potions
- **Drops**: glass bottles, glowstone dust, gunpowder, spider eyes, sugar, sticks, redstone

### Wither Skeleton
- Spawns only in Nether fortress corridors
- Health: 200, 2.4 blocks tall (can walk through 1-block-high passages)
- Attack: stone sword + **Wither effect** (black health bar, 10s duration)
- **Drops**: bones, stone sword (rare), **wither skeleton skull (2.5%)** — required to summon the Wither

### Warden
- Spawns in Ancient Cities (Deep Dark biome)
- Health: 500
- Attack: melee (30 damage) + sonic boom ranged attack (ignores armor, 10 damage)
- **Drops**: none (not intended to be killed for loot)
- **Special**: blind — tracks players by sound and vibrations; inflicts Darkness effect on nearby players; emerges from the ground when sculk shriekers are triggered 3 times

## Neutral / Passive Mobs

### Villager
- Professions: armorer, librarian, farmer, fisherman, etc. (determined by workstation block)
- Trading: uses emeralds as currency; unlocks higher-tier trades
- **Important**: curing a zombie villager (weakness potion + golden apple) grants permanent 1-emerald discounts
- Breeding: requires enough beds and food (bread/carrots/potatoes/beetroot)

### Iron Golem
- Natural spawn: villages with enough villagers (1 per 10 villagers)
- Player-built: 4 iron blocks (T-shape) + 1 carved pumpkin on top
- Health: 100
- **Drops**: iron ingots (3–5), poppies (0–2)
- Protects villagers; attacks hostile mobs

### Ender Dragon
- Location: The End (central island)
- Health: 200
- **Defeat rewards**: 12,000 XP + dragon egg + End gateway portal activated (access to End cities)
- **Strategy**:
  1. Destroy all end crystals (8 total, on tower tops + iron cages)
  2. Use bed explosions or bow to attack the dragon
  3. Melee the dragon when it perches on the fountain

### Wither
- Player-summoned: 4 soul sand (T-shape) + 3 wither skeleton skulls
- Health: 300 (hardest boss in Java Edition)
- Special: gains shield at half health (immune to projectiles), must use melee
- **Drops**: nether star — required to craft a beacon

## Boss Quick Reference

| Boss | Health | Difficulty | Reward |
|------|--------|------------|--------|
| Ender Dragon | 200 | ★★★ | Dragon egg, 12,000 XP |
| Wither | 300 | ★★★★★ | Nether star → Beacon |
| Elder Guardian | 80 | ★★★ | Wet sponge, prismarine; inflicts Mining Fatigue III | Ocean Monument |
| Raid Captain | 24 | ★★ | Bad Omen → triggers raid |
| Breeze (1.21) | 30 | ★★★ | Breeze rod → Mace |

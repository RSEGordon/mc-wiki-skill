#!/usr/bin/env python3
"""
Build Chinese<->English wiki translation mapping for Minecraft.
Uses a hand-crafted dictionary of known translations + English wiki page structure.
Since external search APIs are unreliable, we build the mapping from:
1. Known EN→CN translations for core game terms
2. English wiki page names that map to Chinese terms
3. Simple rules for derivation where possible

Saves to wiki_zh_en_mapping.json
Usage: python3 wiki_translation_builder.py
"""

import os, re, json, sys

SRC_DIR = '/home/rsegordon/桌面/MinecraftFile/Wiki/pages'
OUTPUT_FILE = '/home/rsegordon/桌面/MinecraftFile/wiki_zh_en_mapping.json'

# ============================================================
# Core translation dictionary: English term -> Chinese term
# Priority mappings for known game content
# ============================================================
ZH2EN_CORE = {
    # ---- Blocks ----
    'Stone': '石头', 'Cobblestone': '圆石', 'Dirt': '泥土', 'Grass Block': '草方块',
    'Bedrock': '基岩', 'Obsidian': '黑曜石', 'Crying Obsidian': '哭泣的黑曜石',
    'Sand': '沙子', 'Gravel': '砂砾', 'Clay': '黏土', 'Brick': '砖块',
    'Wood': '木头', 'Log': '原木', 'Planks': '木板', 'Sapling': '树苗',
    'Leaves': '树叶', 'Glass': '玻璃', 'GlassPane': '玻璃板',
    'Water': '水', 'Lava': '岩浆', 'Ice': '冰', 'Snow': '雪', 'Snow Block': '雪块',
    'Iron Ore': '铁矿石', 'Gold Ore': '金矿石', 'Coal Ore': '煤矿石',
    'Diamond Ore': '钻石矿石', 'Emerald Ore': '绿宝石矿石', 'Redstone Ore': '红石矿石',
    'Lapis Lazuli Ore': '青金石矿石', 'Copper Ore': '铜矿石', 'Nether Gold Ore': '下界金矿石',
    'Deepslate': '深板岩', 'Deepslate Iron Ore': '深板岩铁矿石',
    'Netherrack': '下界岩', 'Basalt': '玄武岩', 'Blackstone': '黑石',
    'End Stone': '末地石', 'Purpur Block': '紫珀块',
    'Wool': '羊毛', 'Carpet': '地毯', 'Moss': '苔藓', 'Vine': '藤蔓',

    # ---- Ores & Ingots ----
    'Iron Ingot': '铁锭', 'Gold Ingot': '金锭', 'Diamond': '钻石',
    'Emerald': '绿宝石', 'Redstone': '红石', 'Lapis Lazuli': '青金石',
    'Copper Ingot': '铜锭', 'Netherite Ingot': '下界合金锭',
    'Netherite': '下界合金', 'Ancient Debris': '远古残骸',
    'Coal': '煤炭', 'Charcoal': '木炭', 'Ender Pearl': '末影珍珠',
    'Ender Eye': '末影之眼', 'Blaze Rod': '烈焰棒', 'Blaze Powder': '烈焰粉',
    'Ghast Tear': '恶魂之泪', 'Phantom Membrane': '幻翼膜',
    'Nautilus Shell': '鹦鹉螺壳', 'Heart of the Sea': '海洋之心',
    'Prismarine': '海晶石', 'Sea Lantern': '海晶灯', 'Prismarine Shard': '海晶碎片',
    'Prismarine Crystals': '海晶砂粒', 'Scute': '海龟壳',

    # ---- Redstone ----
    'Redstone Dust': '红石粉', 'Redstone Torch': '红石火把',
    'Redstone Block': '红石块', 'Repeater': '中继器', 'Comparator': '比较器',
    'Piston': '活塞', 'Sticky Piston': '黏性活塞', 'Observer': '侦测器',
    'Hopper': '漏斗', 'Dropper': '投掷器', 'Dispenser': '发射器',
    'Lever': '拉杆', 'Button': '按钮', 'Pressure Plate': '压力板',
    'Tripwire Hook': '绊线钩', 'Trapped Chest': '陷阱箱', 'Daylight Detector': '阳光传感器',
    'Note Block': '音符盒', 'TNT': 'TNT', 'Rails': '铁轨',
    'Powered Rail': '动力轨道', 'Detector Rail': '探测轨道', 'Activator Rail': '激活轨道',
    'Minecart': '矿车', 'Hopper Minecart': '漏斗矿车', 'Command Block': '命令方块',
    'Chain Command Block': '连锁命令方块', 'Repeating Command Block': '循环命令方块',

    # ---- Items & Tools ----
    'Sword': '剑', 'Pickaxe': '镐', 'Axe': '斧', 'Shovel': '铲', 'Hoe': '锄',
    'Helmet': '头盔', 'Chestplate': '胸甲', 'Leggings': '护腿', 'Boots': '靴子',
    'Shield': '盾牌', 'Bow': '弓', 'Crossbow': '弩', 'Trident': '三叉戟',
    'Elytra': '鞘翅', 'Shield': '盾牌', 'Fishing Rod': '钓鱼竿',
    'Carrot on a Stick': '胡萝卜钓竿', 'Warped Fungus on a Stick': '诡异真菌钓竿',
    'Flint and Steel': '打火石', 'Fire Charge': '火球', 'Dynamite': 'TNT',
    'Bucket': '桶', 'Water Bucket': '水桶', 'Lava Bucket': '岩浆桶',
    'Milk Bucket': '奶桶', 'Powder Snow Bucket': '粉雪桶',
    'Spawn Egg': '生怪蛋', 'Name Tag': '命名牌', 'Saddle': '鞍',
    'Horse Armor': '马铠', 'Elytra': '鞘翅',

    # ---- Mobs ----
    'Zombie': '僵尸', 'Husk': '尸壳', 'Drowned': '溺尸', 'Skeleton': '骷髅',
    'Stray': '流浪者', 'Creeper': '苦力怕', 'Enderman': '末影人',
    'Spider': '蜘蛛', 'Cave Spider': '洞穴蜘蛛', 'Silverfish': '蠹虫',
    'Endermite': '末影螨', 'Slime': '史莱姆', 'Magma Cube': '岩浆怪',
    'Blaze': '烈焰人', 'Zombie Pigman': '僵尸猪灵', 'Piglin': '猪灵',
    'Piglin Brute': '猪灵蛮人', 'Zoglin': '僵尸化猪灵',
    'Witch': '女巫', 'Wither Skeleton': '凋灵骷髅', 'Guardian': '守卫者',
    'Elder Guardian': '远古守卫者', 'Shulker': '潜影贝',
    'Villager': '村民', 'Wandering Trader': '流浪商人',
    'Iron Golem': '铁傀儡', 'Snow Golem': '雪傀儡',
    'Ghast': '恶魂', 'Magma Cube': '岩浆怪', 'Wither': '凋零',
    'Ender Dragon': '末影龙', 'Elder Guardian': '远古守卫者',
    'Phantom': '幻翼', 'Dolphin': '海豚', 'Turtle': '海龟',
    'Cat': '猫', 'Fox': '狐狸', 'Ocelot': '豹猫', 'Parrot': '鹦鹉',
    'Bee': '蜜蜂', 'Goat': '山羊', 'Glow Squid': '发光鱿鱼', 'Squid': '鱿鱼',
    'Cod': '鳕鱼', 'Salmon': '鲑鱼', 'Tropical Fish': '热带鱼', 'Pufferfish': '河豚',
    'Bat': '蝙蝠', 'Ravager': '劫毁兽', 'Vex': '恼鬼', 'Evoker': '唤魔者',
    'Vindicator': '卫道士', 'Illager': '灾厄村民', 'Pillager': '掠夺者',
    'Witch': '女巫', 'Trader Llama': '行商羊驼',

    # ---- Dimensions ----
    'Nether': '下界', 'End': '末地', 'Overworld': '主世界',
    'The Nether': '下界', 'The End': '末地',

    # ---- Biomes ----
    'Ocean': '海洋', 'Deep Ocean': '深海', 'Warm Ocean': '暖海', 'Lukewarm Ocean': '温水海',
    'Cold Ocean': '冷水海', 'Frozen Ocean': '冰海', 'Deep Frozen Ocean': '深海冻海',
    'River': '河流', 'Swamp': '沼泽', 'Desert': '沙漠', 'Jungle': '丛林',
    'Savanna': '热带草原', 'Plains': '平原', 'Forest': '森林', 'Taiga': '针叶林',
    'Snowy Tundra': '积雪冻原', 'Snowy Taiga': '积雪针叶林',
    'Mountains': '山地', 'Extreme Hills': '极端山地', 'Wooded Mountains': ' forested Mountains',
    'Mushroom Fields': '蘑菇岛', 'Beach': '海滩', 'Stone Shore': '石岸',
    'Badlands': '恶地', 'Wooded Badlands': '木质恶地',
    'Bamboo Jungle': '竹林', 'Cherry Grove': '樱花树林',

    # ---- Game Mechanics ----
    'Crafting': '合成', 'Smelting': '冶炼', 'Brewing': '酿造',
    'Enchanting': '附魔', 'Anvil': '铁砧', 'Grindstone': '磨石',
    'Smithing': '锻造', 'Smithing Table': '锻造台',
    'Furnace': '熔炉', 'Blast Furnace': '高炉', 'Smoker': '烟熏炉',
    'Cartography Table': '制图台', 'Loom': '织布机', 'Stonecutter': '切石机',
    'Brewing Stand': '酿造台', 'Cauldron': '炼药锅',
    'Beacon': '信标', 'Conduit': '潮涌核心', 'Respawn Anchor': '重生锚',
    ' Ender Chest': '末影箱', 'Shulker Box': '潜影盒',

    # ---- Enchantments ----
    'Protection': '保护', 'Fire Protection': '火焰保护', 'Feather Falling': '摔落保护',
    'Blast Protection': '爆炸保护', 'Projectile Protection': '弹射物保护',
    'Respiration': '水下呼吸', 'Aqua Affinity': '水下速掘',
    'Thorns': '荆棘', 'Depth Strider': '深海探索者', 'Frost Walker': '冰霜行者',
    'Sharpness': '锋利', 'Smite': '亡灵杀手', 'Bane of Arthropods': '节肢杀手',
    'Efficiency': '效率', 'Silk Touch': '精准采集', 'Unbreaking': '耐久',
    'Fortune': '时运', 'Power': '力量', 'Punch': '冲击', 'Flame': '火焰',
    'Infinity': '无限', 'Loyalty': '忠诚', 'Impaling': '穿刺',
    'Riptide': '激流', 'Channeling': '引雷', 'Multishot': '多重射击',
    'Quick Charge': '快速装填', 'Piercing': '穿透', 'Mending': '经验修补',
    'Vanishing': '消失', 'Soul Speed': '灵魂疾行',

    # ---- Potions ----
    'Potion': '药水', 'Splash Potion': '喷溅药水', 'Lingering Potion': '滞留药水',
    'Awkward Potion': '奇怪药水', ' Mundane Potion': '平凡药水',
    'Thick Potion': '浓稠药水',

    # ---- Food ----
    'Apple': '苹果', 'Golden Apple': '金苹果', 'Enchanted Golden Apple': '附魔金苹果',
    'Bread': '面包', 'Carrot': '胡萝卜', 'Golden Carrot': '金胡萝卜',
    'Potato': '土豆', 'Baked Potato': '烤土豆', 'Poisonous Potato': '毒土豆',
    'Beetroot': '甜菜根', 'Melon': '西瓜', 'Pumpkin': '南瓜',
    'Cookie': '饼干', 'Cake': '蛋糕', 'Pumpkin Pie': '南瓜派',
    'Steak': '牛排', 'Cooked Beef': '熟牛排', 'Raw Beef': '生牛肉',
    'Porkchop': '猪排', 'Cooked Porkchop': '熟猪排', 'Raw Porkchop': '生猪肉',
    'Mutton': '羊肉', 'Cooked Mutton': '熟羊肉', 'Raw Mutton': '生羊肉',
    'Chicken': '鸡肉', 'Cooked Chicken': '熟鸡肉', 'Raw Chicken': '生鸡肉',
    'Rabbit': '兔子', 'Cooked Rabbit': '熟兔肉', 'Raw Rabbit': '生兔肉',
    'Cod': '鳕鱼', 'Salmon': '鲑鱼', 'Tropical Fish': '热带鱼',
    'Pufferfish': '河豚', 'Suspicious Stew': '迷之炖菜',
    'Rotten Flesh': '腐肉', 'Spider Eye': '蜘蛛眼', 'Fermented Spider Eye': '发酵蛛眼',

    # ---- Worldgen ----
    'Stronghold': '要塞', 'Nether Fortress': '下界堡垒', 'End City': '末地城',
    'Ocean Monument': '海底神殿', 'Woodland Mansion': '林地府邸',
    'Desert Temple': '沙漠神殿', 'Jungle Temple': '丛林神庙', 'Witch Hut': '女巫小屋',
    'Pillager Outpost': '掠夺者前哨', 'Village': '村庄', 'Shipwreck': '沉船',
    'Buried Treasure': '埋藏的宝藏', 'Ruined Portal': '废弃传送门',
    'Monster Room': '怪物小屋', ' Mineshaft': '废弃矿井',
    'Dungeon': '地牢', 'Lava Pool': '岩浆池',

    # ---- Commands ----
    'Commands': '指令', 'Command': '命令', 'Function': '函数',

    # ---- Technical ----
    'Chunk': '区块', 'Tick': '刻', 'Spawn': '生成', 'Spawning': '刷怪',
    'Game Rule': '游戏规则', 'Advancement': '进度', 'Recipe': '配方',
    'Tag': '标签', 'Dimension': '维度', 'World Border': '世界边界',
}

# Reverse: CN -> EN
EN2ZH_CORE = {v: k for k, v in ZH2EN_CORE.items()}

# Try to guess Chinese title from English page name using simple rules
def guess_zh_title(en_name):
    """Try to guess Chinese wiki title from English name"""
    # Direct match in core dict (EN -> CN)
    if en_name in ZH2EN_CORE:
        return ZH2EN_CORE[en_name]
    # Try with common suffixes removed
    clean = re.sub(r'( Block| Item| Entity| Mob)?( BE| JE)?( \d+)?$', '', en_name)
    if clean in ZH2EN_CORE:
        return ZH2EN_CORE[clean]
    return None

def build_mapping():
    """Build the translation mapping from EN wiki pages"""
    all_files = sorted(os.listdir(SRC_DIR))

    # Collect all EN page names
    pages = []
    for f in all_files:
        if not f.endswith('.txt'):
            continue
        name = clean_name(f)
        if name and len(name) >= 2:
            pages.append(name)

    # Dedupe
    seen = set()
    deduped = []
    for p in pages:
        if p.lower() not in seen:
            seen.add(p.lower())
            deduped.append(p)

    print(f'Total EN pages: {len(deduped)}')

    mapping = {}
    direct_matches = []
    guessed_matches = []
    unmatched = []

    for en_name in deduped:
        # 1. Direct match in core dictionary
        if en_name in ZH2EN_CORE:
            zh = ZH2EN_CORE[en_name]
            mapping[en_name] = {
                'zh_title': zh,
                'zh_url': f'https://zh.minecraft.wiki/w/{zh}',
                'method': 'direct',
                'zh_desc': f'[核心词汇] {en_name} = {zh}',
            }
            direct_matches.append(en_name)
            continue

        # 2. Try guess
        zh_guess = guess_zh_title(en_name)
        if zh_guess:
            mapping[en_name] = {
                'zh_title': zh_guess,
                'zh_url': f'https://zh.minecraft.wiki/w/{zh_guess}',
                'method': 'guessed',
                'zh_desc': f'[推测] {en_name} ≈ {zh_guess}',
            }
            guessed_matches.append(en_name)
            continue

        unmatched.append(en_name)

    return mapping, direct_matches, guessed_matches, unmatched

def clean_name(name):
    n = re.sub(r'\.txt$', '', name)
    n = n.replace('_', ' ')
    n = re.sub(r'#[^#]+$', '', n)
    return n.strip()

def main():
    print('Building EN→CN wiki translation mapping...')
    mapping, direct, guessed, unmatched = build_mapping()

    print(f'\nResults:')
    print(f'  Direct matches: {len(direct)}')
    print(f'  Guessed matches: {len(guessed)}')
    print(f'  Unmatched: {len(unmatched)}')

    # Save
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(mapping, f, ensure_ascii=False, indent=2)
    print(f'\nSaved to {OUTPUT_FILE}')

    # Show samples
    if direct:
        print(f'\nDirect matches (first 20):')
        for en in direct[:20]:
            print(f'  {en} -> {mapping[en]["zh_title"]}')
    if guessed:
        print(f'\nGuessed matches (first 10):')
        for en in guessed[:10]:
            print(f'  {en} -> {mapping[en]["zh_title"]}')

    # Write a reverse lookup too
    reverse = {}
    for en, v in mapping.items():
        reverse[v['zh_title']] = {'en_page': en, 'method': v['method']}

    rev_file = OUTPUT_FILE.replace('.json', '_reverse.json')
    with open(rev_file, 'w', encoding='utf-8') as f:
        json.dump(reverse, f, ensure_ascii=False, indent=2)
    print(f'\nReverse mapping saved to {rev_file}')

if __name__ == '__main__':
    main()

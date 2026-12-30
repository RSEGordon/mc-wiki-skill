---
name: minecraft-wiki
version: 1.7.0
author: RSEGordon + Hermes
description: >-
  Answer any Minecraft Java Edition gameplay question — facts, mechanics,
  strategies, recipes, item properties, mob behaviors, and version differences.
  Always use this skill when the user asks anything about Minecraft knowledge.
  Works completely offline: local Wiki dump, decompiled sources, ChromaDB KB,
  TechMC KB, building/redstone article libraries and the mcdelta version-diff
  index. See `references/` for per-topic playbooks.
  emoji: "📖"
  requires:
    bins: []
  homepage: https://github.com/RSEGordon/mc-wiki-skill
  derived_from: https://github.com/en1r0py1865/minecraft-skill

---

# Minecraft Wiki

ChromaDB + 9 个反编译源码版本 + 本地 Wiki 副本（57K+ 页）—— 老板专属的离线 MC 知识库。

## 安装（拿到这份 skill 的人）

这份正文只有查证流程和模板，数据全在本地，不入库。完整文件（skill、references、mc_wiki 插件、查证与建库脚本）在仓库里：https://github.com/RSEGordon/mc-wiki-skill

- `skill/` → 放进助手的技能目录（Hermes 是 `~/.hermes/skills/minecraft-wiki/`）
- `plugin/` + `lib/tool_result_text.py` → Hermes 插件目录（`~/.hermes/plugins/mc-wiki/`、`~/.hermes/lib/`），重启 gateway 生效
- `scripts/*.py` → `~/.hermes/bin/`；`scripts/build/` 是建库和增量更新用的
- 数据源清单和各项路径见 README。查 ChromaDB 要用带 chromadb + sentence-transformers 的 venv python
- 下文里的 `~/桌面/MinecraftFile`、`/home/rsegordon/...` 是作者机器上的约定路径，按自己机器的布局改

## 题目 → 走哪节（先看这张表）

| 题目 | 入口 |
|---|---|
| 「X 版本加了哪些 Y / Y 在哪个版本加的」 | Step 0.05（Wiki `HistoryLine` 第一行） |
| 「这个机制哪个版本变的 / 以前怎么算 / 为什么改」 | mcdelta 版本差异库 |
| 版本更新内容（玩家向公告） | 群聊场景速查 · 第一优先 |
| 建筑 / 装饰 / 配色 | Step -1 + `references/building.md` |
| 红石 / 电路 / 机器 / 微时序 | 第 7.5 层红石库、第 4 层 TechMC KB |
| 跨版本机制有没有变 | Step 0 |
| 产量 / 数字 / 概率 | Step 0.5 |
| 放置精度 / sub-pixel / 内壁放置 | Step 0.6 |
| 亡灵生物 / 怪物白天烧不烧 | Step 0.7 |
| 中立生物仇恨 / 增援 | Step 0.8 |
| 附魔 / 村民交易概率 | Step 0.9（独立 skill） |

查证顺序、反模式、每层的路径在下面各自的节里。

## 知识库配置

**ChromaDB 路径**: `/home/rsegordon/桌面/MinecraftFile/Base/chroma_db`
**Collection**: `minecraft_wiki_v3`（18.7 万条，必查）

**源码路径**：见 `references/minecraft-source-versions.md`(单一真实来源,只列当前在用的 release + 最新 3 个预览,每次加新删旧改那个文件)。

**预览版管理硬规则（2026-06-12 老板明确）**：永远只保留最新 3 个预览版，超出时最老的 rm 删。release 永久保留不计入 3 个名额。具体当前在用哪些版本 → 看 `references/minecraft-source-versions.md`。

**本地 Wiki**: `~/桌面/MinecraftFile/Wiki/pages/`（5.6 万页，1.21+ 全部 release changelog 都在本地）。

**翻译映射 JSON**（4 个位置，用 mapping JSON 翻译不要绕 KB）：
- 英→中：`wiki_zh_en_mapping_reverse.json`（5,218 条）
- 中→英：`wiki_zh_en_mapping.json`（8,575 条）

**TechMC（Graduate Texts in Minecraft）知识库（2026-07-15 新增）**：
- 数据源：https://github.com/techmc-wiki/Articles（CC BY-NC-SA 4.0 非官方 MC 技术文档，原始 markdown 在 GitHub 仓）
- ChromaDB 路径：`/home/rsegordon/桌面/MinecraftFile/TechMC/kb/chroma_db`
- Collection：`techmc_v1`（1186 chunks，zh 741 + en 445，含 41/41 zh↔en frontmatter 双向映射）
- 归一化 pages：`/home/rsegordon/桌面/MinecraftFile/TechMC/kb/pages/{zh,en}/<chapter>/`
- 翻译映射：`techmc_zh_en_mapping.json` + `_reverse.json`
- 覆盖主题：方块更新 / 红石组件 / 微时序 / 区块系统 / 实体运动 / 树场 / 史莱姆科技 / 组件与特性 等深度机制解析
- **优先级**：比本地 Wiki 副本更专业（是 GTMC Collective 团队写的源码级解读），比 Minecraft Wiki 更深入红石/刻时序细节
- 维护 skill：`knowledge-base/techmc-wiki-kb`

## mcdelta 版本差异库（2026-11-11 新增，问「哪个版本变的」优先走这里）

**路径**：`~/桌面/MinecraftFile/MC/mcdelta/`（9739 条差异 / 449 个版本 / 正文 236 万字）
**来源**：`Fallen-Breath/mcdelta`（WTFPL），站点 mcdeltasearch.hotpad100c.workers.dev
**查法**：`python3 ~/.hermes/bin/mcdelta_search.py <关键词>`

**它跟其它几个源的分工**，别混着用：

| 源 | 记什么 | 何时用 |
|---|---|---|
| 本地 Wiki | 现在是这样 | 查当前事实、数值、配方 |
| Wiki `HistoryLine` | 哪个版本加入的 | 「X 是什么时候加的」 |
| 官方 changelog / 公告 | 这版新增了什么 | 玩家向更新内容 |
| TechMC KB | 深度机制解析 | 红石、刻时序、区块系统 |
| **mcdelta** | **同一机制上一版怎么算、这版怎么算、什么场景能看出差别** | **「X 是哪个版本变的」「Y 以前怎么算的」「为什么改」** |

**触发场景**（任一命中就去查）：

- 问某个机制的版本变迁：「加载票什么时候改的」「活塞推动上限变过吗」
- 问「以前是不是这样」：「1.14 之前重启后还留着吗」
- 问两个版本之间行为差别，尤其是 wiki 只写当前状态、changelog 只写新增的情况

**实战教训（2026-11-11）**：群里问「下界传送门加载票是哪个版本的、重启后能不能恢复」，
凭印象答成「1.14 改成限时 300 tick」。mcdelta 里查出来是 **25w02a** 才把票据存进世界、
重启后能恢复；1.21.4 及之前那张票据只在内存里，停世界就没了。
**版本变迁题凭印象一定错，先查再答。**

**两个坑**：

1. **搜索词用官方中文名，别用俗称。** 数据里是「下界传送门」，不是「地狱门」。`alias_map.json` 做了双向展开，但覆盖不全，查不到时换个说法。
2. **专有名词必须带 n-gram 才搜得到。** jieba 会把「加载票」切成「加载 + 票」、单字被丢。索引已经补了 2-4 字 n-gram，重建索引时别把那段删掉。

## 群聊场景速查（2026-10-28 老大拍板）

群里问 MC 的时候**不要联网搜**，也别试着跑 ChromaDB 脚本（群聊权限只放行只读文件）。

### 第一优先：玩家向公告产物（中文，最适合群里说话）

老大有个本地小工具在跑版本公告，产物就在
`~/桌面/MinecraftFile/MC/版本更新公告/`，一个版本最多三件：

```
26.4-snapshot-4_玩家向公告.md    正文，中文玩家向公告（读这个回答）
26.4-snapshot-4_玩家向公告.pdf   排版好的 PDF（当附件发）
26.4-snapshot-4_玩家向公告.png   长图（当附件发）
```

**进来先读 `~/桌面/MinecraftFile/MC/版本更新公告/index.md`** —— 版本一览表，
标明每个版本有 md / pdf / png 哪些。查到文件名之后：

**读完索引必须再 `ls -t ~/桌面/MinecraftFile/MC/版本更新公告/ | head` 核对一遍。**
索引是手工/脚本刷出来的，会滞后：2026-11-15 群里问「最新是什么版本」，索引停在
10-28 的 `26.4-snapshot-6`，而目录里早就有 `-7` 和 `-8` 了，照着索引答就答错了。
**目录里有、索引里没有 → 以目录为准**；顺手跑 `python3 ~/.hermes/bin/mc_announce_index.py` 把索引刷好。

**回答说「最新版本」时，release 和 snapshot 必须分开报**，别混成一个数：
去索引里找没有 `-snapshot-` / `-pre-` / `-rc-` 后缀的那条，那才是最新正式版。


- **读 `.md` 的内容来回答**，这是中文玩家向公告，有「一句话总结 / 分节正文 / 玩家影响 / 技术备注」，直接能用
- **回答的同时把 `.pdf` 或 `.png` 作为附件发出去**，一句 `MEDIA:<绝对路径>` 就行，群聊允许发这个目录里的公告附件
- 如果索引里标「仅 md，没附件」，就只贴文字，别硬凑

### 第二优先：本地 Wiki 原文（产物里没有的版本才来这查）

| 问什么 | 读哪里 |
|---|---|
| 有哪些版本页 / 最新快照是哪个 | `~/桌面/MinecraftFile/Wiki/changelog_index.md` |
| 版本更新了什么（官方原文） | 索引里查到文件名，再读 `pages/<文件名>` |
| 某物品 / 方块 / 生物 | 先在 `pages/` 按名字找，再读那个文件 |
| 中文名 → 英文 | `~/桌面/MinecraftFile/wiki_zh_en_mapping_reverse.json` |
| 某物在哪版加入 | 页里的 `HistoryLine` 字段，第一行 = 首次加入版本 |

**一个坑**：同一版本常有四五种文件名写法（`26.4 Snapshot 4` / `26.4 snapshot 4` /
`26.4-snapshot-4` / `26.4-snap1`），**只有 Wiki 索引里那个 `file` 是正文**，其它多半只有一行
`#REDIRECT`。读错了会以为页面是空的。

**索引什么时候更新**：本地 Wiki 入了新版本之后跑一次
`python3 ~/.hermes/bin/mc_changelog_index.py`；公告产物有变化跑
`python3 ~/.hermes/bin/mc_announce_index.py`。两个都是重新扫目录、归并别名、过滤空页。

## 答题模板（2026-06-14 用户拍板标准）

每个 MC 知识题按这个结构答，不许自己加段落。

## 老板硬偏好：MC 任务第一动作必读本 skill（2026-07-14 实战立，2 次纠正）

老板原话："你他妈的根本不按skill走是吧" + "你他妈直接搜session记录多简单"。

### 铁律

- **MC 任何知识题第一动作 = `skill_view('minecraft-wiki')`**，禁止直接 `web_search` / `find` / `grep`
- **MC 历史数据查 = `session_search()` 不 `find` / `grep`**（任何"之前老板答过 / 实战过 / 类似问题"）

### 触发场景

- 老板问 mob 行为 / 版本差异 / 1.21.x 机制 / 附魔概率 / 村民交易
- 老板问源码行号 / 方法签名 / 跨版本对比
- 老板贴 wiki 文字问真假

### KB 环境铁律（2026-07-29 老板拍板）：必须用 venv python，不要换工具

老板原话："你他妈下次再跟我说工具跑不通，换一个方法，我妈给你妈杀了"。

**任何 KB / ChromaDB 查询 = 必须用 venv python**：

```bash
/home/rsegordon/.hermes/hermes-agent/venv/bin/python3 /tmp/hermes_sandbox_search/<task>.py
```

**为什么必须用 venv python（2026-07-29 实战核到）**：

- venv python = cp311 + **numpy 2.4.3 兼容** + chromadb 1.5.8 已装 + KB 322,556 chunks 可查 ✅
- 系统 `/usr/bin/python3` = numpy 2.4.4 但 `_multiarray_umath.cpython-312-x86_64-linux-gnu.so` 不兼容 cp311 = **ImportError** ❌
- `execute_code` 内嵌 sandbox python = numpy 2.4.4 + 缺 chromadb = **失败** ❌

**标准查询脚本**：

```python
import chromadb
c = chromadb.PersistentClient(path='/home/rsegordon/桌面/MinecraftFile/Base/chroma_db')
coll = c.get_collection('minecraft_wiki_v3')

results = coll.query(
    query_texts=['<查询词>'],
    n_results=8,
    where={'lang': 'zh'}  # 中文 KB 必加
)
for i, (doc, dist) in enumerate(zip(results['documents'][0], results['distances'][0])):
    print(f'\\n--- 命中 {i+1} 距离 {dist:.3f} ---')
    print(doc[:800])
```

**反模式（绝对禁止）**：

1. ❌ 用 `execute_code` 跑 chromadb（sandbox 没装）
2. ❌ 用 `/usr/bin/python3` 跑 chromadb（numpy 不兼容 cp311）
3. ❌ 工具跑不通就走 web_search（KB 是一手数据，web_search 是二手摘要）
4. ❌ 工具跑不通就报告老板（**先**自己排查环境问题）

详见 vault 05-长期记忆 里「KB / ChromaDB 查询环境铁律」那张卡（`vault_query.py "ChromaDB" --dir 05-长期记忆`），源文件是 `~/.hermes/memories/long_term.md`。

### 5.5 精确数值的取数位置（2026-10-20 老板拍板·写代码必守）

**写代码 / 建知识库时，精确数字（配方数量、采集等级、燃料时长、护甲值）语义检索拿不到，必须读本地 Wiki 原文的结构化字段。**

| 要什么 | 读哪个字段 | 例子 |
|---|---|---|
| 配方材料+数量 | `{{crafting}}` 模板的 `A1= B2=` 位置 | `Wooden Pickaxe.txt` → A1=Any Planks B1=Any Planks C1=Any Planks / B2=Stick B3=Stick |
| 采集等级 | infobox `| tool = X` 或正文 "has a mining level of N" | `Stone.txt` → `| tool = wooden pickaxe` |
| 燃料时长 | `=== Fuel ===` 段 | `Coal.txt` → "smelting up to 8 items" |
| 护甲值 | "provides {{armor|N}} armor points" | `Iron Chestplate.txt` → `{{armor|6}}` |
| 熔炼关系 | `{{Smelting}}` 模板（**位置参数**） | `Raw Iron.txt` → `{{Smelting\n|showname=2\n|Raw Iron\n|Iron Ingot\n|0.7\n}}` |

**`{{Smelting}}` 是位置参数不是 Input=/Output=** —— 解析时按行拆、跳过 `showname=` 这类参数行、剩下按顺序是 [原料, 产物, 概率]。

**⚠️ 两个概念不能混（老板亲自纠正过）**：

1. **"能挖" ≠ "能掉落"** —— Wiki `Stone.txt` 原文: "Stone can be mined using a [[pickaxe]], in which case it drops [[cobblestone]]. **When mined without a pickaxe, it drops nothing.**" → 徒手采集等级 = **-1**，木镐 = **0**
2. **mining level 实际值**：徒手 -1 / 木鎬 0 / 金鎬 0 / 石鎬 1 / 铁鎬 2 / 钻石鎬 3 / 下界合金 3（Wiki 标 4 但注明 functionally identical to 3）
3. **「mining level」≠「tier」** —— 说“工具等级”时先确认指的是哪个。mining level 就是上面那串（徒手 -1 起）；tier 是另一套枚举，两个同名不同义，混着写会把表填错。
4. **护甲值 ≠ 减伤比例** —— 下界合金护甲值只有 8，但带 3 韧性；只看 armor 数值算出来的减伤是错的，韧性会把高伤害的削减抬上去。

**建知识库的标准做法**：脚本批量抽 Wiki → 落 JSON → 程序 require。知识不硬编码在代码里。

### 5 层查证顺序（按需逐层走，2026-07-15 TechMC 加入升 4→5）

1. `references/` 实战模板（cross-version / undead-sun-burn / zombie-piglin / **building 建筑与装饰** 等）
2. ChromaDB KB query（`minecraft_wiki_v3`，18.7 万条）
3. 本地源码（1.21.1 / 26.1.2 / 26.2 / 26.3-snapshot 系列反编译）
4. **TechMC KB（`techmc_v1`，1186 chunks）—— 2026-07-15 新增，深度机制题优先走这里**：
   - 触发：方块更新 / 红石组件 / 微时序 / 区块系统 / 实体运动 / 树场 / 史莱姆科技等"机制深度解析"题
   - 不适用：版本 changelog / 具体物品配方 / 生物图鉴等通用 Wiki 内容
   - 查法：`/usr/bin/python3 -c "import sys; sys.path.insert(0,'/home/rsegordon/.local/lib/python3.12/site-packages'); import chromadb; c=chromadb.PersistentClient(path='/home/rsegordon/桌面/MinecraftFile/TechMC/kb/chroma_db').get_collection('techmc_v1'); print(c.query(query_texts=['<关键词>'], n_results=5, where={'lang':'zh'}))"`
5. 本地 Wiki 副本（`~/桌面/MinecraftFile/Wiki/pages/`，5.6 万页）

### 第 7 层：建筑资料库（2026-12-06 加）

**位置**：`~/桌面/MinecraftFile/Building/articles/<分类>/*.md`，索引在同目录 `README.md`。
**vault 镜像**：`~/.hermes/obsidian-vault/10-建筑笔记/`（跑 `python3 ~/.hermes/bin/vault_build.py --only building` 刷新）。

**跟 TechMC 的分工**：TechMC 收红石/区块/微时序这类**机制**；这个库收建筑、装饰、配色、雕塑这类**设计方法**。

**查法**：建筑类问题先读 `references/building.md`（速查 + 硬事实 + 15 色系调色板），需要展开的技法再进这个库按分类找。已收录：

| 分类 | 文件 | 内容 |
|---|---|---|
| 01-基础与比例 | 轮廓与比例-进阶建筑方法论 | 轮廓优先、5×5×5 粒度、主次、精度一致、各风格关键线条、比例推荐 |
| 02-配色与材质 | 五步改造法-调色板与层次 | 调色板 → 深度 → 纹理 → 细节 → 外景 |
| 03-屋顶与结构 | 六种屋顶做法 | 双坡 / A 字形 / 平顶 / 蝴蝶 / 复折 / 孟莎 |
| 04-内饰与家具 | 家具做法-官方wiki摘编 | 20 多件家具的具体材料与做法 |

**收录硬规矩**：必须有出处 URL + 可信度标注；AI 生成的垃圾站文章一律不收（`README.md` 里有排除名单，mczfw / play-deep 已拉黑）。**回答时引用要说出是社区经验还是官方 wiki。**

**⚠️ 这个库是方法论库，不是标准库（2026-12-06 老板点出来的）**：建筑有很强的主观性，库里没有「必须这样」的规范。答建筑问题时的口径 —— 给选项 + 给理由 + 让问的人自己判断，**不要说「建筑必须做 X」**。硬事实（高度上限、刷怪亮度、方块名）照旧可以直接当结论；层高、比例、坡度这类标了「一般/通常」的是经验值。两个流派都成立时两个都说，别挑一个当唯一答案。

### 第 7.5 层：红石资料库（2026-12-06 加）

**位置**：`~/桌面/MinecraftFile/Redstone/articles/<分类>/*.md`，索引在同目录 `README.md`。
**vault 镜像**：`~/.hermes/obsidian-vault/11-红石笔记/`（跑 `python3 ~/.hermes/bin/vault_build.py --only redstone` 刷新）。

**五个分类**：`01-基础`（tick/信号强度/充能/元件）、`02-数电`（逻辑门真值表、加法器）、`03-模电`（比较器、容器读数）、`04-生电`（生存电路、时钟、脉冲）、`05-械电`（活塞、飞行器）、`06-储电`（锁存器、触发器、存储器）。

**引用口径**：**游戏事实**（信号强度 15、活塞最多推 12 块、中继器 1~4 红石刻、比较器两模式、真值表）可以直接当结论说；**工程惯例**（「高频别用火把」「线要物理隔开」「生存优先可维护」）要说「通常/建议」。**不许凭印象写 tick 数和信号强度**。

**注意**：「生电」在社区里指**生存电路**，不是「生物电」。

**外部原文库（2026-12-06 爬的）**：`~/桌面/MinecraftFile/Redstone/external/`，两个源共 44 页 / 1.2 MB 原始 wikitext：

| 源 | 页数 | 有什么 |
|---|---|---|
| `zh-minecraft-wiki/` | 17 | 中文 Wiki 的 `红石电路`、`红石电路/充能与激活`、`逻辑电路`、`红石元件列表`、`红石更新`、各元件页（中文名最准） |
| `technical-minecraft-wiki/` | 27 | Technical Minecraft Wikia：`0-tick pulses`(14K)、`Piston Mechanics`(11K)、`Breaking Bedrock`(24K)、`Tick`、`TNT duping`、`Village Chaining`、各类农场页 |

用法：查原始描述直接 grep 这个目录；`*.wiki.txt` 带表格模板最全，`*.md` 是剥标记纯文本。

**抓取方式（以后补抓照这个走）**：两个站都是 MediaWiki，走 `api.php?action=query&prop=revisions&rvprop=content` 拿 wikitext，绕开 Cloudflare；脚本模板见 `/tmp/crawl_redstone.py`（已跑完，可重跑补页）。**nbtca.github.io 超时打不开；MCBBS 纪念版有反爬；MineMev/MineSchematic 是二进制 .litematic，不能当文字知识用。**

### 第 6 层：`TechMC/articles/` 原文（2026-11-22 加，Wiki 翻完之后才走）

**位置**：`~/桌面/MinecraftFile/TechMC/articles/<分类>/<篇名>.zh.md`，图在同级 `img/`。

**和第 4 层的区别**：第 4 层 `techmc_v1` 是 ChromaDB 切片（1186 chunks），只覆盖 TechMC 官方那 129 篇；
这一层是**原文 md**，除了官方篇目，还收外面来的整本技术资料。查得到具体某一段、能引原话，
切片库返回的是相关 chunk，位置和上下文都可能断。**两层的用途不一样，别互相替代。**

**什么时候走**：Wiki 和前面几层都没有、或者只有一句话带过，而问题问的是**机器怎么搭、参数怎么定、
为什么这么设计**这类实践问题。

**现有分类**：

| 目录 | 内容 |
|---|---|
| `Storing/` | 储电体系。目前收了《非编码全物品详细解读 v1.1.0》（Lirrum，B站专栏），讲全物品架构、大类处理、水道物流、整流、盒流、排布细节 |

**查法**（插件里已经封好，不用自己写正则）：

```python
mode="techmc"  query="<问题里的关键词>"
```

服务端会做：剥 frontmatter → 按空行切段 → 每段按「命中词数 + IDF 加权词频」打分 → 返回得分最高那一段。
所以 **query 就直接写问题本身**，不用挑词，也不用换英文。实测「漏斗上铺水道多久挡一次水」
能精确落到「推荐每隔 5 格就挡一次水」那句。

**这批文档的局限**：图很多（《非编码全物品》92 页 114 张），但**检索只看 md 文字，不看图**。
图在正文里只是一行 `![](./img/xxx.png)`，信息量为零。所以：

- 文字写清的结论，能答
- 只在图里、正文只写「如下图所示」的，答不出来
- 补图时顺手在正文里用一句话把图上讲的东西写出来，这条信息才进得了检索

**5 层走完仍不够才允许 `web_search`** —— 且 web_search 命中后还要回溯到本地一手源码 / Wiki 校核。

### 反模式（禁忌）

- ❌ **直接 web_search** —— 老板"不按 skill 走"原话场景。本地有一手源码 + KB，web_search 给二手摘要
- ❌ **直接 find / grep** 找历史数据 —— 老板原话"你他妈直接搜 session 记录多简单"
- ❌ **跳过 skill_view 直接调 references 内容** —— SKILL.md 是入口

### Step 0.05："X 版本加了哪些 Y / Y 在哪个版本加入"题查证顺序（2026-07-26 老板实战立）

**问"X 版本后加了哪些新唱片 / 新方块 / 新 mobs / 新物品 / 哪个版本加的"类问题** = **第一动作 = Wiki `HistoryLine` 字段**，**不要先翻源码**。

#### 翻车现场（2026-07-26 实战）

老板问"1.21.1 → 26.2 加了哪些新唱片 + Tears / Lava Chicken 是不是新加的"。

- ❌ **错误做法（agent 实际操作）**：跳过 Wiki `HistoryLine` 字段，直接 `grep -oE "MUSIC_DISC_[A-Z_]+ = " Items.java` 在 1.21.1 / 26.1.2 / 26.2 三个反编译源码里做 set diff
- ✅ **正确做法**：直接 `grep "HistoryLine" "Music Disc Tears.txt"` 拿 Wiki 镜像 changelog 第一行 = `1.21.6|dev=25w20a|...Added music disc "Tears"` —— 一行就答完了

**根因**：5 层查证顺序 §1 → §5 是 `references/` → KB → 源码 → TechMC → Wiki。但 Wiki 才是 changelog 镜像的**首选**（Mojang 官方 changelog 转抄到 Wiki 的字段）。当问题是"哪个版本加的"时：

| 顺序 | 数据源 | 适用问题 |
|---|---|---|
| **第 1 步** | Wiki `HistoryLine` 字段（`~/桌面/MinecraftFile/Wiki/pages/<page>.txt`）| **"X 版本加的什么 / Y 在哪个版本加的"** = changelog 镜像 |
| **第 1.5 步** | **mcdelta 差异库**（`python3 ~/.hermes/bin/mcdelta_search.py <词>`）| **"这个机制哪个版本变的 / 以前怎么算 / 为什么改"** = 机制前后对比，比 HistoryLine 细 |
| 第 2 步 | ChromaDB KB `minecraft_wiki_v3` 搜文档摘要 | 模糊查询 / 跨页关联 |
| 第 3 步 | 反编译源码 `Items.java` / `EntityType.java` / `Block.java` 等 set diff | 当 Wiki 字段缺失 / 老板要源码行号验证 |
| 第 4 步 | TechMC KB `techmc_v1` | 深度机制题（方块更新 / 红石 / 微时序）|
| 第 5 步 | `web_search` 兜底 | 前 4 步都答不上才走 |

#### 实战查证命令（任何"X 版本加的 Y"题必跑第 1 步）

```bash
# 1. 找相关 Wiki 页（按名称 + 按别名）
ls ~/桌面/MinecraftFile/Wiki/pages/ | grep -iE "<item>|<topic>" | sort -u

# 2. 每个候选页抓 HistoryLine 段（不要用宽泛正则搜版本号 — 会被正文顺带的版本号干扰）
cd ~/桌面/MinecraftFile/Wiki/pages/
for f in "Music Disc <Name>.txt" "Music Disc <other-case>.txt"; do
  echo "=== $f ==="
  # HistoryLine 第一行 = 该物品"首次加入"版本（这是 Mojang changelog 镜像字段）
  grep -m 3 -E "HistoryLine" "$f" | head -3
done

# 3. 主索引页（如 Music Disc.txt / Music Discs.txt）通常有 == History == 段或 == List of discs ==
#    列出全部物品 + 每条历史 = 比单页 grep 更全
grep -A 1 "Music Disc <Name>" "Music Disc.txt" | head
```

#### `HistoryLine` 字段解码（2026-07-26 实战）

```text
{{HistoryLine||1.21.6|dev=25w20a|[[File:Music Disc Tears JE1 BE1.png|32px]] Added music disc "Tears".}}
```

字段顺序：`版本` | `dev=快照号` | `描述`。例：
- `1.21.6|dev=25w20a` = Java 版 1.21.6（snapshot 25w20a）正式加入
- `26.2|dev=snap7` = Java 版 26.2（snapshot 7）正式加入
- `1.21.7|dev=Release Candidate 1` = Java 版 1.21.7 Release Candidate 1 加（不是 1.21.7 release 本身）

**判定要点**：
- `HistoryLine` 第一行 = 该物品首次加入版本（不是改动版本）
- 后续 HistoryLine 是后续版本的调整（如稀有度调整 / loot 表改动 / 24w21a jukebox song definition 改造）
- 如果物品有 Java + Bedrock 双重发布时间，Java 通常在第一条，Bedrock 在后续 HistoryLine
- **快照号 ≠ release 号**：snapshot 25w20a 是 1.21.6 的快照；release 1.21.6 是该 snapshot 整理后的稳定版

#### 反模式（禁忌）

1. ❌ **跳过 Wiki `HistoryLine` 直接翻源码 `Items.java` set diff** —— Wiki 已经把版本写明，源码 diff 只能验证 item ID 存在，**不**告诉你"什么时候加的"（源码里没时间戳）
2. ❌ **用宽泛正则 `[0-9]+\.[0-9]+` 抓版本号** —— Wiki 正文到处是版本号（"Minecraft 1.0.14 was released on..."，"in 1.19..." 这种顺带提），grep 命中 = 一堆噪声 + 难定真版本
3. ❌ **只看 infobox `added` 字段不看 HistoryLine** —— infobox `added` 字段有时缺失 / 简写（"1.16" vs "20w16a" vs "1.16.0 Beta 1.16.0.57"），HistoryLine 永远全
4. ❌ **把"Wiki 没写"当"Y 没加"** —— 双重查证：HistoryLine + 源码反编译 set diff 都做了还没找到，才报"找不到"
5. ❌ **把 Java 版 HistoryLine 当 Bedrock 版** —— Java 和 Bedrock 唱片 / 物品加入时间经常不同步（如 Pigstep Java 1.16 / Bedrock 1.16.0.57 Beta）

### Step -1：建筑 / 装饰 / 好看类问题（2026-12-06 加）

**问「怎么建好看」「屋顶怎么收」「用什么方块配色」「屋里为什么不刷怪」「建筑高度上限」这类** = 先读 `references/building.md`，不要直接语义检索 KB。

原因：库里 43 万 chunk 绝大多数是英文正文，中文问「建筑怎么搭」会返回兔子、海晶石砖台阶这种无关结果。

那份 md 分两大块写清楚了：

- **基础常识**：尺寸表（1 格 = 1 米、玩家 1.8、门 2×1、能过的最低净高 2、舒适净高 3、层高 4~5、房间 5×5 起）、部件名词（地基/勒脚/腰线/檐口/山墙/屋脊/女儿墙）、十步建造顺序、装饰件清单（楼梯台阶墙当线脚、活板门当百叶窗、铁栏杆锁链当栏杆）
- **色彩搭配**：配色三条原则（2~3 主色 + 1 点缀、同色系换粗糙度、深压底浅在上）、七种风格的选块套路、**15 个色系的方块清单（中英对照，译名取自官方 zh_cn）**，问「红色系用什么方块」直接照表挑

硬事实部分（Y -64~320、敌对生物要方块光 0 且天空光 ≤7、光照强度表）都有出处；设计方法部分标了是通行做法不是官方规则，答的时候要说「一般」。要具体建筑类型再按标题去查 `Tutorial_Shelters` / `Tutorial_Building a metropolis_*` / `Tutorial_Construction`。

### Step 0：跨版本 L1 fact 题（2026-07-03 老板实战立）
**问"X 版本后 Y 机制是否变了 / 失效"类问题** = 走 3 源查证（KB + 4 个反编译源码 + changelog） + 5 段答题模板（L1 fact 直答 + 数字例子 + 跨版本对比表 + 源码证据 + changelog 证据）。完整实战见 `references/cross-version-mechanism-l1-fact-2026-07-03.md`。

### Step 0.5：产量 / 数字 / 概率题（2026-07-04 沙漠兔场实战立）

**问"X farm 一小时产多少 Y / Z 理论上限 / spawn 概率"** 类题 = **先理论上限，再折扣中位**两档都给，**不替老板问"是不是理论上限"**。完整 5 段模板见 `references/efficiency-yield-probability-faq-2026-07-04.md`。核心 4 反模式：

1. ❌ 用"chunk 数 × 期望"算 cap——实际是 9×9 chunk 共享一个 cap
2. ❌ 只报理论上限不主动给折扣版——老板问"实际"时回头补 = 浪费老板 1 轮
3. ❌ 漏 baby rabbit 不掉物（`LivingEntity.java:574 shouldDropLoot` 返回 `!isBaby`）——先 grep isBaby 再算产
4. ❌ 套"cap 立刻清零"当默认——理论上界 ≠ 实际可达，未明确时按实际预期答

### Step 0.6：物品放置精度 / sub-pixel 放置（2026-07-07 Cushion 实战立）

**问"为什么 X 能放小数点后 N 位 / Y 物品放错位置 / Z 内壁放置" 类问题** = 走 MC 物品放置通用特性查证（4 步机制 + 2 源对比）。**根因是 raytrace 命中精确小数 + 物品 useOn 不取整 = MC 通用特性，不是某物品特异 bug**。

**触发条件**（任一即触发）：
- 老板说"X 能精确到小数点后 5 位" / "漏斗/炼药锅/堆肥桶内壁能放" / "物品卡在方块里" / "实体放在奇怪位置"
- 任务涉及"实体放置精度" / "实体悬浮高度" / "useOn 实现" / "wouldSurviveAt 算法"
- 老板问"这是 bug 还是 feature"

**MC 物品放置通用特性（4 步）**：

1. **raytrace 命中精确小数**：`context.getClickLocation()` 返回 raytrace 命中精确点（双精度浮点，**5 位小数是 Double.MIN_VALUE 链式运算残差**）
2. **物品 useOn 不取整**：多数 `Item.useOn(UseOnContext)` 用 `context.getClickLocation().y` 直接调 `getSpawnAABB` / `BlockPlaceContext.getClickedPos`，**不**做 `Math.floor` / `Math.round` 取整
3. **实体 spawn 走 `snapTo` = `setPosRaw`**：`Entity.snapTo` 用 `setPosRaw`（**不**调 `setPos` 钩子，**bypass 子类 override 的 setPos**）—— 视觉位置 `this.position` 保留精确小数，**不**强制对齐整数
4. **存活判定 = 1/64 薄层 + collshape 相交**：多数实体 `wouldSurviveAt(AABB)` 算法 = 在占用区下方 1/64 厚度扫描，**任意方块 collshape 跟这层相交 = 通过判定**

**结论**：漏斗 / 炼药锅 / 堆肥桶等"非完整方块 collshape" = collshape 跟 1/64 薄层相交 = 玩家**可在任意 Y 高度（包括 5 位小数）放实体**——**这是 MC 通用特性，不是某物品 bug**。

**判别硬信号**：
- 老板说"5 位小数能放" / "内壁能放" = **不要**判定"是 bug" = **先**查 useOn 是不是用 `getClickLocation().y` 不取整
- 老板说"贴顶部放置" / "贴某个面" = **看** raytrace 命中的是哪个 face + y 坐标
- 跟 Item Frame / Painting 对比 = 它们走 `getAdjacentPos()` 强制取整 = **没有** sub-pixel bug = 装饰实体里 Cushion 是**唯一**走 sub-pixel 路径的

**修法**（Mojang 想修的话）：
```java
// 方案 A：取整到方块顶面（最严）
double topY = blockPos.getY() + 1.0;
entityPos = Vec3.atCenterOfWithY(blockPos, topY);

// 方案 B：1/16 精度对齐 0.0625（保留细微自由但限制为像素对齐）
double alignedY = Math.round(context.getClickLocation().y * 16.0) / 16.0;
```

- **实战验证点**（任何"sub-pixel 放置"题必跑）：
- `grep "context.getClickLocation" <Item>.java` → 查 useOn 用不用精确小数
- `grep "snapTo\|setPosRaw" <Item>.java` → 查 spawn 走不走 setPosRaw
- `grep "wouldSurviveAt\|getSpawnAABB" <Item>.java` → 查放置判定逻辑
- 跟同 release 类似实体对比（如 Cushion vs Item Frame / Painting）

### Step 0.7：亡灵生物 / 怪物行为机制题（2026-07-08 老板实战立）

**问"X 生物白天烧不烧 / 头盔能不能挡 / 为什么 Y 不烧"类问题** = 走 3 源查证（源码 + Wiki + changelog）+ 5 段模板（L1 fact + 隐藏坑 + 跨版本对比表 + 源码行号 + 反模式）。完整实战见 `references/undead-sun-burn-mechanics-2026-07-08.md`。

**核心发现**：`Mob.isSunBurnTick()` 在 1.21.1 / 26.1.2 / 26.3 三个版本**完全一致**（写 5 年没动过）；26.3 起把"白天"判定抽成 `EnvironmentAttributes.MONSTERS_BURN` 属性，12542 tick 设 false / 23460 tick 设 true。

**反模式**：
1. ❌ 凭印象答"末影人不烧因为 teleport" —— 源码里 EnderMan.java 全文搜不到 `sun/burn/ignite` = **根本不走 burnUndead** = Notch 当年特例
2. ❌ 把 Phantom / Enderman 当默认会被烧 —— 这俩是**完全跳过 burnUndead**的特例
3. ❌ "光照 > 0 就烧" —— 必须 `> 0.5` + 概率项 `random.nextFloat() * 30.0 < (br - 0.4) * 2.0`（光照 0.6 约 13% 概率 tick 烧）
4. ❌ 头盔一定挡 —— `sunProtectionSlot()` 可被 override（ZombieHorse / ZombieNautilus 改 CHEST）

**实战查证命令**（任何"X 生物烧不烧"题直接跑）：
- `grep -rn "isSunBurnTick\|burnUndead\|sunProtectionSlot" ~/桌面/MinecraftFile/src_26.1.2/net/minecraft/world/entity/`
- `grep -rn "isSunSensitive" ~/桌面/MinecraftFile/src_26.1.2/net/minecraft/world/entity/`
- `grep -n "baseTick\|tick()" <Mob>.java` → 找完全跳过 burnUndead 的特例

### Step 0.8：中性生物仇恨传播 / 增援机制题（2026-07-14 实战立）

**问"X 中立生物（z.piglin / 狼 / 村民铁傀儡 / 末影人）被攻击后增援机制 / 仇恨广播 / 群组追击"类问题** = 走 3 源查证（ZombifiedPiglin 源码 + NeutralMob interface + HurtByTargetGoal.alertOthers）+ 5 段模板。

**核心发现（ZombifiedPiglin 1.21.1 / 26.1.2 / 26.2 / 26.3 预览 实战）**：

- **"增援"在 z.piglin 上 = 通知同类进愤怒一起追打玩家**，**不是刷新同类**
- `SPAWN_REINFORCEMENTS_CHANCE = 0.0`（`createAttributes()`）= 刷怪增援**从来没生效**（Zombie 父类是 > 0 才生效）
- 26.1.2 加 `randomizeReinforcementsChance()` override 防止父类改回非 0
- 26.2 起扩展 = `maybeAlertOthers()`（每 4-6 秒 + 需要 LOS + 通知当前 target 周围同类）
- 1.21.5 修 XP 掉落（MC-295966）= 父类 `LivingEntity.dropExperience` 加 `!isAngry()` 检查（推测，本机无 1.21.5 源码验证）

**实战查证命令**：
- `grep -n "setAlertOthers\|SPAWN_REINFORCEMENTS\|randomizeReinforcements\|alertOthers\|maybeAlertOthers" <Mob>.java`
- `grep -rn "setAlertOthers" ~/桌面/MinecraftFile/src_*/net/minecraft/world/entity/ai/goal/target/HurtByTargetGoal.java`
- `diff ~/桌面/MinecraftFile/src_26.1.2/<Mob>.java ~/桌面/MinecraftFile/src_26.2/src/<Mob>.java`

完整实战见 `references/zombie-piglin-reinforcement-xp-cross-version-2026-07-14.md`。

### Step 0.9：附魔 / 村民交易概率题（2026-07-03 实战立）

走 `minecraft-enchant-probability` skill（独立 skill，本 skill 不重复）。

# MC 版本 changelog 解析工作流

> 用法：用户问"X 版本更新了啥" / "26.2 相对 26.1 改了什么" / "26.3 啥时候出" —— 走这个 reference

## 触发词

- "X 版本更新了什么"
- "X.Y vs X.Z 有什么区别"
- "X.Y.Z changelog"
- "X 加入了什么新东西"
- 用户明确要求"出 PDF / 出报告 / 写文档"

## Step 1: 拿 wiki 主 changelog

**首选 wiki**:
- 主页: `https://minecraft.wiki/w/Java_Edition_{VERSION}` (例: `26.2`)
- 主页含"Additions / Changes / Fixes"三段
- **直接 web_extract 抓**——不绕过 wiki

**辅助页面**:
- `/Development_versions` —— 列所有 snapshot/pre/rc 的累积改动
- 关键 snapshot 单独抓（`Snapshot 4` 加遥测 / `Snapshot 5` 加 Explosive / `Snapshot 6` 加 Hot / `Snapshot 8` Vulkan 回滚）

**截断了怎么办**:
- 优先抓最关键版本（snapshot 1 加主内容 / 最后一个 snapshot 加收尾）
- 抓 `/Development_versions` 通常能拿全部
- 失败时 fallback 到 `web_search site:minecraft.wiki`

## Step 2: 拿 26.2 release jar（如果需要源码验证）

**Mojang 官方 version manifest**:
```bash
curl -sL "https://launchermeta.mojang.com/mc/game/version_manifest.json" -o /tmp/vm.json
python3 -c "
import json
vm = json.load(open('/tmp/vm.json'))
for v in vm['versions']:
    if '26.2' in v['id']:
        print(v['id'], '->', v['url'])
"
```

**拿 server jar url**:
```bash
curl -sL "{version_json_url}" | python3 -c "
import json, sys
d = json.load(sys.stdin)
print(d['downloads']['server']['url'])
"
```

**下载 + 反编译**:
```bash
# 26.2 走 bundler jar, 真游戏 class 在子 jar
unzip -o server-26.2.jar "META-INF/versions/*" -d decompiled/
# 真 jar = META-INF/versions/26.2/server-26.2.jar
unzip -o META-INF/versions/26.2/server-26.2.jar "net/minecraft/world/level/block/StemBlock.class" -d ext/
java -jar cfr.jar ext/StemBlock.class > StemBlock.java
```

**关键类的关键 jar 路径**:
- `META-INF/versions/26.2/server-26.2.jar` (24.95MB)
- Blocks.java 含所有新方块注册

## Step 3: 源码对比（如果用户要"和上版本对比"）

**拿旧版本 jar**:
- 26.1 没有 release jar, **用 26.1.2 hotfix**（覆盖 95% 改动）
- 走 version manifest 查 26.1.2

**反编译关键类**:
```bash
# 26.1.2 真 jar 在 META-INF/versions/26.1.2/server-26.1.2.jar
unzip -o server-26.1.2.jar "META-INF/versions/26.1.2/server-26.1.2.jar" -d decompiled-26.1.2/
unzip -o decompiled-26.1.2/META-INF/versions/26.1.2/server-26.1.2.jar "net/minecraft/world/level/block/StemBlock.class" -d ext/
```

**核心类对比清单**:
- `StemBlock.java` (作物茎) — 162 行, 26.1.2 vs 26.2 行数一致 = 逻辑未改
- `CropBlock.java` — 169 行
- `AttachedStemBlock.java` — 158 行
- `ServerLevel.java` `tickChunk()` — 33 行, 26.1.2 vs 26.2 一字未改
- `GameRules.java` — `RANDOM_TICK_SPEED` 默认 3, 一致

**diff 模式**:
```bash
diff <(java -jar cfr.jar .../StemBlock.class) <(java -jar cfr.jar .../StemBlock.class) | head -50
```

**常见 diff 类型**:
- `@Override` 注解加/去 — **无逻辑意义**, 跳过
- `(Block)this` 转换去 — **CFR 输出差异**, 跳过
- 注释行变化 — 跳过
- 真改逻辑 — **重点标注**

## Step 4: 写报告（如果用户要 PDF）

**报告结构**（10 节模板）:
1. 主题概览（更新代号 + 时间 + 协议 + Java 要求 + 开发周期）
2. 新增内容（按重要度排序）
3. 技术性变化
4. 生物生成调整
5. 修复的 bug（选重要的）
6. **源码对比**（用户最看重的事实 — "我现有农场兼容吗"）
7. Hotfix 预测
8. 对现有玩家影响（农产/红石/性能/服务器分块）
9. 5 个有趣的细节
10. 参考链接

**报告长度**: 10-15KB markdown
**PDF 生成**: pandoc + 内联 CSS (主题色) + weasyprint + pdftoppm + PIL 长图
**Pipeline**:
```bash
pandoc report.md -o report.html --standalone --metadata title="..."
# 内联 CSS 进 html
python3 -c "import re; html = open('report.html').read(); css = open('report.css').read(); html = html.replace('...', f'<style>{css}</style>'); open('report_inline.html', 'w').write(html)"
weasyprint report_inline.html report.pdf
pdftoppm -r 100 report.pdf page -png
# PIL 拼接
```

**报告 push**:
- 搬 `~/桌面/OpenClawFile/FileShare/调研报告/`
- 直链走 `frp-run.com:45775/files/download/调研报告/...`
- **不要编 rseg.club 假域名**

## Step 5: 给用户的"兼容影响"必答

**这是用户最关心的事**——任何版本 changelog 报告**必须**有这一段:

| 维度 | 改动 | 用户影响 |
|------|------|----------|
| 农产 | StemBlock 改了没 | 0 兼容或 X% 兼容 |
| 红石 | tickChunk 改了没 | 0 兼容或 X% 兼容 |
| 性能 | 渲染器/光照 | 潜在 +5-15% FPS |
| 服务器 | 数据包格式 +X.Y | 强升, 不向下兼容 |
| Java | Java 版本 | +N 版本强制 |

## 反模式（2026-06-17 教训）

- ❌ **反推用户农场参数凑结果**（"湿润比 16% 让数字对上"）— 用户骂"不要凑我这边的效率"
- ❌ **算命式计算**（"大概率水流延迟"）— 用户骂"算了别算了"
- ❌ **硬塞 1534 字报告** + 表格密度超高 — 用户骂"回复太人机"
- ❌ **wiki 没抓全就开写** — 主页面截断时只看到一半内容
- ❌ **用 26.1 release jar** — 26.1 没 release, 用 26.1.2 hotfix (95% 一致)
- ❌ **跳过源码对比直接写** — 用户要知道"我现有农场兼容吗"

## 已知坑

### wiki 截断
- `web_extract` 抓 wiki 主页面超过 ~5000 chars 会截断
- **解决**: 抓最关键 snapshot + `/Development_versions` 拿累积

### 26.1 没 release jar
- Mojang 跳过了 26.1 release, 直接 26.1.1 / 26.1.2 hotfix
- **解决**: 用 26.1.2（最接近 release, hotfix 只动 Vulkan 兼容）

### bundler jar 嵌套
- 26.2 server-26.2.jar 是 bundler, 真游戏 class 在子 jar
- **解决**: 路径 `META-INF/versions/26.2/server-26.2.jar` (24.95MB)

### CFR 反编译差异
- 同一逻辑不同版本反编译, 注释行 + 类型转换 + @Override 可能不同
- **解决**: diff 出来后先 grep 掉这些无意义 diff, 只看真改逻辑

## 参考

- wiki 主页面: https://minecraft.wiki/w/Java_Edition_26.2
- 开发版本: https://minecraft.wiki/w/Java_Edition_26.2/Development_versions
- Mojang version manifest: https://launchermeta.mojang.com/mc/game/version_manifest.json
- CFR 反编译: https://github.com/leibnitz27/cfr
- 26.2 完整 changelog 报告: `~/桌面/OpenClawFile/FileShare/调研报告/MC-26.2-Chaos-Cubed-版本解析-2026-06-17.md`

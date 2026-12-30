---
name: mc-version-decompile-pipeline
description: 完整 pipeline — 26.2-rc-1 server.jar 下载 + CFR 0.152 反编译（2026-06-12 首次跑通）
---

# MC 新版本下载 + 反编译完整 Pipeline

**2026-06-12 实跑验证**（26.2-rc-1）：从 piston-data.mojang.com 下载 → CFR 0.152 反编译 → 4849 .java 文件落地，约 6 分钟。

## 1. 找下载链接

**不要直接去 mojang.com 找**（官方 changelog 页不挂 jar 下载）。走 **mcversions.net**：

```
https://mcversions.net/download/<version>
```

例如 `https://mcversions.net/download/26.2-rc-1` → 页面里找 `piston-data.mojang.com/v1/objects/.../server.jar` 链接。

**页面 grep 模式**（curl 抓页面后）：

```bash
curl -s https://mcversions.net/download/26.2-rc-1 | grep -oE 'href="[^"]*server[^"]*\.jar"' | head -1
```

得到官方 piston-data.mojang.com 链接，形如：
```
https://piston-data.mojang.com/v1/objects/6e65feb9b2ac017030924af9d663e714c2464fbd/server.jar
```

## 2. 下载 server.jar

```bash
mkdir -p /tmp/mc<version> && cd /tmp/mc<version> && \
  curl -L -o server.jar "<piston-data-url>" && \
  ls -la server.jar && file server.jar
```

实测 **60.9 MB**（外层 bundler），下载约 8 秒（8MB/s）。

## 3. 解压外层 + 找内层

**server.jar 是 bundler 格式**，**直接反编译只能得到 `net.minecraft.bundler.Main` 的 3 个 stub 类**。真实字节码在：

```
META-INF/versions/<version>/server-<version>.jar
```

解压：

```bash
unzip -q server.jar -d extracted && \
  ls -la extracted/META-INF/versions/<version>/
```

实测内层 jar **24.9 MB**（26.2-rc-1）。

## 4. CFR 0.152 反编译

**用 CFR，不要用 Fernflower**——本环境的 Fernflower 是损坏的（HTML stub 而非真实 JAR），skill 主文档里写得很清楚。

CFR 路径：`/tmp/cfr-0.152.jar`（2.1MB）

如果文件不在，先下载：

```bash
curl -L -o /tmp/cfr-0.152.jar \
  "https://repo1.maven.org/maven2/org/benf/cfr/0.152/cfr-0.152.jar"
```

**反编译命令**：

```bash
cd /tmp/mc<version> && \
  java -jar /tmp/cfr-0.152.jar \
    --outputdir <目标输出目录> \
    extracted/META-INF/versions/<version>/server-<version>.jar
```

**目标输出目录约定**：`/home/rsegordon/桌面/MinecraftFile/src_<version>/`（跟现有快照同根）

实测输出 **4849 个 .java 文件，约 36MB 源码**（26.2-rc-1 体积比 snapshot 小，是因为 CFR 输出结构更精简——**不是反编译残缺**）。

## 5. 验证完整性

跑完 CFR 后**必须**做 3 步验证（不要直接信任"几千个文件"计数）：

```bash
# 1. 文件数
find <输出目录> -name "*.java" | wc -l

# 2. 关键类是否存在（按版本可能不同，举 26.2 例子）
find <输出目录> -name "*.java" | xargs grep -l \
  "HangingMossBlock\|PotentSulfurBlock\|SulfurSpikeBlock\|DragonFlightHistory" 2>/dev/null

# 3. Block.java 总数对比（如果跟其他版本差太多说明反编译异常）
for d in src_<已存在的其他版本>; do
  count=$(find "/home/rsegordon/桌面/MinecraftFile/$d" \
    -name "*Block.java" -path "*/world/level/block/*" 2>/dev/null | wc -l)
  echo "$d: $count Block.java files"
done
```

26.2-rc-1 验证结果：4849 文件，关键类都在，Block.java 数与其他 26.2 快照持平（304）。

## 6. 预览版管理硬规则

**保留最新的 3 个预览版**（2026-06-12 用户明确要求）：

- 接收一个预览版（snapshot / pre-release / rc）反编译后
- 列出当前所有 `src_26.2_*` 目录 + 按修改时间倒序
- 保留最新 3 个，**最老的 mv 到 `~/.Trash/`**（不要直接 rm，反悔还能找）

**当前保留的 3 个预览版**（2026-06-12 清理后）：

| 目录 | 类型 | 大小 |
|---|---|---|
| `src_26.2-rc-1` | 26.2 release candidate 1 | 36M |
| `src_26.2_pre_1` | 26.2 pre-release 1 | 118M |
| `src_26.2_snapshot_7` | 26.2 snapshot 7 | 118M |

`src_26.2_snapshot_6` 已被移到 `~/.Trash/src_26.2_snapshot_6_<日期>/`。

**不删的非预览版**：`src_1.21.1/`（1.21.1 release）、`src_26.1.2/`（26.1.2 release）—— release 稳定版长期保留。

**清理建议做成半自动**：每次新反编译一个预览版后，**先列 26.2_* 数量 → 超过 3 个就 mv 最老的**。

## 7. 反编译后立刻能做的验证（用 26.2-rc-1 实跑过）

| 类 | 验证内容 |
|---|---|
| `EnderDragon.java` + `EnderFlightHistory.java` | 末影龙复活祭坛机制（与 `references/release-mechanics-1.21-26.2.md` 沉淀的 26.2-snap7 对比——看 26.2 改没改） |
| `HangingMossBlock.java` | 26.2 新加的悬挂苔藓块，跟"MossBlock 蔓延机制"是同一条研究线索 |
| `PotentSulfurBlock.java` + `PotentSulfurBlockEntity.java` | 26.2 硫磺方块家族（含间歇泉） |
| `SulfurSpikeBlock.java` | 26.2 硫磺尖刺 |

## 8. 时间预算

| 步骤 | 时间 |
|---|---|
| mcversions.net 找链接 | 30s |
| 下载 server.jar 60MB | 8s |
| 解压外层 | 5s |
| CFR 反编译 | 3-5 分钟 |
| 验证关键类 | 10s |
| **总计** | **~6 分钟** |

## 已知陷阱

- **不要用 Fernflower**——本环境 Fernflower 损坏（HTML stub）
- **不要相信 "find .java | wc -l" 高数字 = 反编译成功**——必须 grep 关键类（snapshot 6 反编译文件数比 snapshot 7 多但质量不一定更好）
- **CFR 输出 36M vs 其他版本 118M 体积差异**——是反编译产物结构精简，不是残缺
- **解压时 workdir 不能含中文**（`桌面/...` 触发 "disallowed character"）——必须 `cd` 内联在 command 里
- **预览版命名规范**：Mojang 官方下载的版本号要**带连字符或下划线**（`26.2-rc-1` / `26.2_pre_1`），但**目录命名**本地用 `_` 还是 `-` 不影响（搜索时两种都试）
- **预览版日期**通过目录的 mtime 判断（不是目录内的文件），别被 CFR 输出时间戳误导

## 相关文档

- `references/release-block-stats.md` — 1.21.1 → 26.2 跨版本方块/物品统计（基于 snapshot 7/8 数据）
- `references/release-mechanics-1.21-26.2.md` — 跨版本机制改动（基于 snapshot 7 源码）

新加预览版后**这两个 references 都需要追加新版本的数据**——本 pipeline 是这两个文档的"数据源"。

## workflow 决策树

```
问："MC 26.X 的 Y 机制是什么？"
  │
  ├─ 26.X 已在本地反编译？
  │   ├─ 是 → 直接 grep 源码（不查 KB）
  │   └─ 否 → 走本 pipeline（6 分钟）
  │
  ├─ 问题是 cross-version 机制（如 1.21.1 → 26.2 改了吗）？
  │   ├─ 是 → grep 多个版本的 changelog + 源码对比
  │   └─ 否 → 单一版本 grep
  │
  └─ 问题在 KB / Wiki 已有 → 不需要源码，KB 够用
```

**判断"是否需要反编译"的信号**：
- 用户说"1.21+ 改了吗" + 机制不熟 → 必反编译
- 用户说"源码里这个怎么实现的" → 必反编译
- 用户问"XX 方块/生物在哪个版本加的" → 优先 KB + changelog
- 用户问"XX 怎么工作（机制原理）" → KB + 1 个版本的源码够用

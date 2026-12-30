# 当前在用 MC 源码反编译版本清单

> **本文件 = 单一真实来源**。每次加新快照 / 删旧快照,只改本文件,**不**改 SKILL.md。
> 老板硬规则(2026-06-12 立):永远只保留最新 3 个预览版,超出时最老的 rm 删。release 永久保留不计入 3 个名额。

## 版本分类 (两大类, 跟 mc_version_pipeline.py 同步)

| 大类 | 具体类型 | 命名示例 | 公告 | src_ 保留 |
|------|---------|---------|------|----------|
| **快照类** (snapshot_class) | snapshot | `26.3-snapshot-9` | 短公告 6 页 | 最新 **3** 个 (老的 rm) |
| **快照类** (snapshot_class) | pre-release | `26.4-pre1` | 短公告 6 页 | 同上 (跟 snapshot 共用 3 个名额) |
| **快照类** (snapshot_class) | rc (Release Candidate) | `26.3-rc-1` | 短公告 6 页 | **独立保留**,不占 3 个名额 |
| **正式版类** (release_class) | release | `26.3` | 长公告 30+ 页 | **永久保留** |
| **正式版类** (release_class) | hotfix | `26.3.1` | 长公告 30+ 页 | 同上 (跟 release 共用) |
| skip | 愚人节 | (含 "april"/"joke"/"20w14infinite" 等关键字) | 跳过 | 不下载 |

## 老板硬规则

- 2026-06-12 立: 永远只保留最新 **3** 个快照类 (snapshot + pre-release 共用 3 个名额), 超出时最老的 rm 删。
- 正式版类 (release + hotfix) 永久保留, 不计入 3 个名额。
- 2026-09-11 老板拍板: **rc 算快照类,独立保留不占 3 个名额**(rc 是 release 倒计时过渡版,丢了再不下就没了)。
- **命名用横杠**: 目录统一 `src_<maj>_<min>-<pre1|snapshot-N>` (例如 `src_26.3-snapshot-9`), 横杠不替下划线 (跟 8-21 修正一致)。

## 当前保留(2026-09-11 状态)

### Release(永久保留)
| 版本 | 路径 | .java 数 | 备注 |
|---|---|---|---|
| 1.21.1 | `~/桌面/MinecraftFile/src_1.21.1/` | 6623 | 老 release |
| 26.1.2 | `~/桌面/MinecraftFile/src_26.1.2/` | 4789 | 上一 release |
| 26.2 | `~/桌面/MinecraftFile/src_26.2/` | 4849 | 当前 release |

### 预览版(snapshot + pre-release 共用 3 个名额)
| 版本 | 路径 | .java 数 | 发布时间 | build |
|---|---|---|---|---|
| 26.3-snapshot-8 | `~/桌面/MinecraftFile/src_26.3-snapshot-8/` | (待统计) | 2026-08-12 | `f56c190d1deda0a8e63592ae07b1cd7f26cccd3e` |
| 26.3-snapshot-9 | `~/桌面/MinecraftFile/src_26.3-snapshot-9/` | (待统计) | 2026-08-17 | `9580afcd37c63cb01e81d5d9f836f21b4d21c540` |
| 26.3-snapshot-10 | `~/桌面/MinecraftFile/src_26.3-snapshot-10/` | (待统计) | 2026-08-25 | `82cf54c229336e243fbf50d9f2a6a49734731d0d` |

### Pre-release (跟 snapshot 共用 3 个名额,占 3 个)
| 版本 | 路径 | .java 数 | 发布时间 | build |
|---|---|---|---|---|
| 26.3-pre-1 | `~/桌面/MinecraftFile/src_26.3-pre-1/` | (待统计) | 2026-09-01 | `1e6e3a06cc13cf6975a0921b272ab544798d4b06` |
| 26.3-pre-2 | `~/桌面/MinecraftFile/src_26.3-pre-2/` | (待统计) | 2026-09-04 | `1dcf227881b28b21cc1d03ba830273f0d2d26319` |
| 26.3-pre-3 | `~/桌面/MinecraftFile/src_26.3-pre-3/` | (待统计) | 2026-09-08 | `74b30963f532fa08c5f32311cc7caa0de41bf29e` |

### RC (Release Candidate,独立保留,不占 3 个名额)
| 版本 | 路径 | .java 数 | 发布时间 | build |
|---|---|---|---|---|
| 26.3-rc-1 | `~/桌面/MinecraftFile/src_26.3-rc-1/` | (待统计) | 2026-09-10 | `7ae096efda2563d58a0c01575256f3db7669d386` |

### 跳过(本轮没下,等下一轮)
- ❌ `26.3-rc-2` (2026-09-11 10:34 UTC 发布, `26191a9be8f6bc3490dc368f94700a28508e04f1`, 老板拍板"先不管 rc-2" → 留空)

**build 号抓法** = piston-meta.mojang.com version JSON 的 `downloads.server.sha1`（= outer server.jar sha1 = Mojang 用的 git commit hash）。详见 `~/.hermes/skills/minecraft-version-report/references/build-hash-extraction.md`。

## 待删 / 待下(超出 3 个名额)

- ❌ `src_26.3-snapshot-1/`(下划线,旧目录名,**早删了**)
- ❌ `src_26.3-snapshot-2/`(横线,**早删了**)
- ❌ `src_26.3-snapshot-3/`(2026-07-07 出的,本地**从未下载**)
- ❌ `src_26.3-snapshot-5/`(2026-08-21 删 — snapshot-9 出来后超名额)
- ❌ `src_26.3-snapshot-6/`(2026-08-21 删 — snapshot-9 出来后超名额)

## 反编译工具
- **CFR 0.152**(所有 src_ 目录都用这个反编译)

## 路径查找命令(agent 实战用)

```bash
# 找当前所有 src_ 目录
ls -d ~/桌面/MinecraftFile/src_* | grep -v '\.bak'

# 算每个目录 .java 数
for d in $(ls -d ~/桌面/MinecraftFile/src_* | grep -v '\.bak'); do
  echo -n "$(basename $d): "
  find "$d" -name "*.java" 2>/dev/null | wc -l
done
```

## 加新 / 删旧 流程

**新增快照**:
1. 复制一个新 `src_26.3-snapshot-N/` 目录 (**横杠命名**, 跟正式一致 — 8-21 修正)
2. **检查数量**:如果预览版已 ≥ 3 个,**先 rm 最老的预览版**(本表最上面那行 snapshot-N)
3. 更新本表"预览版"段,新增一行 + 旧的最老那行删掉
4. **抓 build 号**(走 `references/build-hash-extraction.md` 的 4 步流程)

**新增 release**:
1. 复制 src_X.Y/ 目录
2. release 不计入 3 个名额,直接加进"Release"段
3. 更新本表"Release"段
4. **抓 build 号**(同上)

**绝对禁止**:
- ❌ 在 SKILL.md 里写具体 snapshot 号(snapshot 号会过期,信息硬编码会失效)
- ❌ 在 references 里写 grep/diff 命令时硬编码 `src_26.x` 路径(改用变量或指向本表)
- ❌ build 号填 "(待 wiki 确认)" 之类的占位符 —— **必须走 piston-meta.mojang.com 抓**
- ❌ 目录名用下划线 (`src_26_3_snapshot_9`) —— **必须用横杠** (`src_26.3-snapshot-9`)。8-21 修正, 老下划线目录已重命名

## 历史教训(8-04 实战)

- skill.md 原本硬编码 snapshot-2(7-02 立的),现在都 snapshot-7 了,信息过期。改成本文件作为单一真实来源,skill.md 只指向本文件。
- build 号第一次写"(待 wiki 确认)"——wiki 没 build 字段,改走 piston-meta.mojang.com `downloads.server.sha1`(实测 snap6 的 build = outer server.jar sha1,规律正确)。
- chromium 写 `/tmp/<file>.pdf` 不写盘(snap 沙箱) —— PDF 必须先写 `/home/rsegordon/` 再 mv。详见 minecraft-version-report skill。
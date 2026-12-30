# MC 机制解释视觉渲染 — 全部失败案例档案

**结论先行**：MC 机制类解释**禁止画任何图示**——一律用纯文字 + 数字公式。
**适用范围**：所有 MC 机制问题（树/方块/红石/生物/村民/掉落）—— 不仅是树高。
**用户定稿时间**：2026-06-08。

---

## 翻车案例：3 种画图方案全部失败

### 案例 1：LaTeX `\\colorbox` + `\\begin{array}{c}` 堆叠（2026-06-08）

**尝试的代码**（fancy oak 树高对比）：
```latex
$$
\begin{array}{c}
\colorbox{green!60!black}{\phantom{X}}\colorbox{green!60!black}{\phantom{X}}\colorbox{green!60!black}{\phantom{X}}\colorbox{green!60!black}{\phantom{X}} \\
\colorbox{brown}{\phantom{X}}\colorbox{brown}{\phantom{X}}\colorbox{brown}{\phantom{X}}\colorbox{brown}{\phantom{X}}\colorbox{brown}{\phantom{X}}\colorbox{brown}{\phantom{X}} \\
\colorbox{green!50!yellow}{\phantom{X}} \\
\end{array}
$$
```

**实际 QQ 渲染结果**：原样输出 `\\colorbox{green!60!black}{\\phantom{X}}` 文本，**没渲染成色块**。

**根因**：
- `\\colorbox` = `xcolor` 包扩展，**QQ markdown 用的 MathJax/KaTeX 简化版不支持**
- `\\begin{array}{c}` = 复杂矩阵环境，**QQ 也不支持**
- QQ 渲染层只解析 `$$...$$` 和 `$...$` + 基础符号，**`\\colorbox` / `\\begin{array}` 全部原样输出**

### 案例 2：Unicode 块字符（`████` / `██`）密度图

**尝试的代码**：
```
Fancy oak:
  ████
  ██
 ██████  ← 干
 █████
 ████
███████  ← 干加宽 (树冠)
 ███
███████
   █
```

**实际 QQ 渲染结果**：渲染成功——但**太丑**。

**问题**：能渲染但视觉上**信息密度低、颜色缺失、字符宽度不均**——用户看完依然不明白树高对比。

### 案例 3：Emoji 彩块（`🟩` / `🟫`）

**尝试**：用 emoji 绿方块/棕方块代替色块。

**实际 QQ 渲染结果**：QQ 的 emoji 渲染**宽度不一、对齐错位、不同客户端显示不一致**——比 Unicode 更糟。

---

## 用户最后拍板的"正解"（2026-06-08）

**方案**：纯文字 + 数字公式 + 必要时基础 LaTeX 表格。

**实际回答**（重写后）：
```
**Fancy oak 树干**：
- 最短 4 块（极端最小情况）
- 最长 = 你头顶留的空间 - 2
- 数字例子：头顶留 6 块空 → 干 4 块；头顶留 10 块空 → 干 8 块；头顶留 14 块空 → 干 12 块
- 场景：玩家种树想长高就多留空间，超过 14 块就长不出来
```

**为什么这个方案赢**：
- ✅ QQ 完美支持（纯文本）
- ✅ 不依赖任何渲染引擎
- ✅ 数字例子用户能**直接套用**（"我头顶留 7 块空会怎样"→ 5 块干）
- ✅ 没有任何视觉歧义

---

## 何时可以画图

**基本永远不要**。但以下情况**可以**用基础 LaTeX 表格（`\\begin{array}{l|c|c}`）：

| 场景 | 是否可用 | 原因 |
|---|---|---|
| 树高对比 | ❌ 不要 | 用数字例子 + 文字 |
| 红石信号方向 | ❌ 不要 | 用文字描述"先 X 后 Y" |
| 方块硬度表 | ✅ 可以 | 表格 QQ 渲染 OK |
| XP 数值排序 | ✅ 可以 | 表格 QQ 渲染 OK |
| 附魔不兼容 | ✅ 可以 | 表格 QQ 渲染 OK |

**判定原则**：**纯信息（数字/属性）** 可以表格；**空间结构（高度/形状/方向）** 一律文字。

---

## SSOT

- **minecraft-wiki/SKILL.md** 顶部"⚠️ MC 机制解释两条不可妥协的硬规则"段
- **minecraft-wiki/SKILL.md** "## MC 机制解释强制规范"段（详细规则 + 反例/正例）
- **productivity/answer-style/SKILL.md** "## 2026-06-08：MC 机制解释'画图'反模式"段

修改本规则需要更新**三处**。

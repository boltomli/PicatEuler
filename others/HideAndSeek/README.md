# 🐾 躲猫猫（Hide and Seek）拼板解谜游戏

## 🎮 游戏概述

一款考验空间推理的动物拼板解谜游戏。  
玩家需要将 **4 块带镂空图案的小板**，分别以正确的旋转和翻转方向覆盖到一块印有动物的大板上，使透过镂空孔洞恰好露出指定组合的动物。

---

## 🧩 游戏组件

### 主板（6×6，按象限存储）

主板分为四个 **3×3 象限**（Q0 左上、Q1 右上、Q2 左下、Q3 右下）：

```
┌───────────┬───────────┐
│ Q0        │ Q1        │
│  E  ·  L  │  G  ·  L  │
│  Z  G  Z  │  ·  Z  E  │
│  R  L  E  │  L  R  G  │
├───────────┼───────────┤
│ Q2        │ Q3        │
│  R  E  Z  │  ·  ·  ·  │
│  G  ·  G  │  ·  R  L  │
│  L  ·  R  │  G  E  Z  │
└───────────┴───────────┘
```

| 符号 | 动物 |
|:----:|:----:|
| E | 🐘 象（Elephant） |
| L | 🦁 狮（Lion） |
| Z | 🦓 斑马（Zebra） |
| G | 🦌 瞪羚（Gazelle） |
| R | 🦏 犀牛（Rhino） |
| · | 空格（Empty） |

---

### 遮盖板（4 块，各 3×3）

每块板子带有固定形状的镂空图案，可以 **旋转（0°/90°/180°/270°）** 以及 **水平翻转（左右镜像）**。

> `██` = 遮住 · 空白 = 镂空（动物可见）

#### 形状 1（可旋转×4 + 翻转×4 = **8 种方向**）

```
██ ██ ·
·  ██ ██
·  ██ ██
```

#### 形状 2（旋转对称，共 **2 种方向**）

```
██ ██ ██
·  ██ ·
██ ██ ██
```

#### 形状 3（可旋转，共 **4 种方向**）

```
██ ·  ██
██ ·  ██
██ ██ ██
```

#### 形状 4（可旋转×4 + 翻转×4 = **8 种方向**）

```
██ ██ ·
██ ██ ██
██ ·  ██
```

---

## 🎯 游戏目标

将 4 块遮盖板**各放置于主板的一个象限**（Q0/Q1/Q2/Q3 各一块，可任意分配），并选择合适的旋转和翻转方向，使透过所有镂空孔洞恰好露出以下动物组合：

| 动物 | 目标数量 |
|:----:|:--------:|
| 🐘 象 | **3 只** |
| 🦁 狮 | **1 只** |
| 🦓 斑马 | **1 只** |
| 🦌 瞪羚 | **2 只** |
| 🦏 犀牛 | **1 只** |

> 共露出 **8 格动物**（另可能露出空格，不影响目标）

---

## 🔧 放置规则

- 4 块遮盖板**一一对应**主板的 4 个象限（每个象限放且只放一块）
- 4 块板分配到 4 个象限的顺序可以任意互换
- 每块板可选择旋转方向（4 种）和是否翻转（最多 8 种方向组合）

---

## 🔬 穷举分析结果

| 模式 | 每种形状方向数 | 唯一解数量 |
|:----:|:--------------:|:----------:|
| 仅旋转（v1 原始行为） | 4 / 2 / 4 / 4 | **1 个** |
| 旋转 + 翻转（v2） | 8 / 2 / 4 / 8 | **13 个** |

所有解均露出空格（·），这是允许的。

### 解的分布（v2，含翻转）

| 形状分配方案 | 解的数量 |
|:----------------------------:|:--------:|
| Shape1@Q0, Shape3@Q1, Shape2@Q2, Shape4@Q3 | 2 |
| Shape1@Q0, Shape3@Q1, Shape4@Q2, Shape2@Q3 | 8 |
| Shape2@Q0, Shape3@Q1, Shape4@Q2, Shape1@Q3 | 3 |

---

## 通用接口

所有版本共享**统一的接口**：

```python
solve(target: dict[str, int] | None = None) -> list[dict]
```

- **参数** `target`：dict 形式指定各动物目标数量，未指定的动物默认为 0。`None` 使用默认目标。
- **返回值**：每个解是一个 dict，包含 `'assignment': [(shape_idx, quad_idx, orient_idx), ...] x 4`

```python
from solve_v4 import solve     # 或 v2, v3, main, final, v6, fusion, rapid, ultra

# 原题目标（默认）
sols = solve()                                             # 13 个解

# 自定义目标（只需指定关注的动物，其余默认为 0）
sols = solve({'E': 2, 'L': 2, 'Z': 1, 'G': 2, 'R': 1})   # 23 个解
sols = solve({'E': 3, 'G': 3, 'R': 1})                     # 5 个解

# 解的结构
sols[0]  # {'assignment': [(0, 0, 1), (2, 1, 2), (1, 2, 0), (3, 3, 0)]}
         #   shape 0 → Q0 orient#1, shape 2 → Q1 orient#2, ...
```

---

## 🤖 开发历程

### 第一步：游戏规则重建（`solve.py` → 说明文档）

原始的 `solve.py` 仅包含裸代码（棋盘数据、mask 数组、穷举循环），没有任何注释或说明。  
从代码出发反推并重建游戏说明：棋盘的 6×6 象限结构及各格动物分布、4 块遮盖板的镂空图案及旋转规则、目标动物组合的含义、遮盖逻辑（素数乘积编码的巧妙设计）。

### 第二步：加入翻转支持（`solve_v2.py`）

在原始 `solve.py` 只支持旋转的基础上，加入翻转（水平镜像）支持。实现 `_flip_h()`、`orientations()` 统一生成旋转+翻转的所有不重复方向。结果：解从 **1 个**增至 **13 个**。

### 第三步：性能优化 v3（`solve_v3.py`）

v2 采用全量 `product()` 穷举，耗时约 **31 ms**。v3 引入：
- **预计算查找表**：对每个（形状, 象限）组合预先计算 `product_value → [orientation, ...]`
- **逐象限剪枝**：Q0→Q1→Q2→Q3 顺序枚举，整除性检查剪枝
- **Q3 O(1) 查找**：前三个象限确定后，直接字典查找

耗时从 **31 ms** 降至 **0.14 ms**，提速约 **200 倍**。

### 第四步：MITM + SWAR（`main.py`）

大模型从游戏机制出发自主设计解法，最终产出：
- **Meet-in-the-Middle**：拆成 (Q0,Q1) 和 (Q2,Q3) 两组
- **SWAR**：5 种动物计数打包进 25-bit 整数，单次减法+mask 检测溢出
- **全量两两预计算**：模块加载时预枚举所有 pairwise 组合

实测默认目标 **~111 µs/call**。

### 第五步：v3 框架下的运行时优化（`solve_v4.py`）

独立基于 v3 框架优化：
1. **位掩码表示**：9-bit 整数替代 list
2. **预提取迭代列表**：消除热循环中 dict-view 创建
3. **紧凑去重键**：36-bit 整数的 `seen` set
4. **24 排列预打包**：模块加载时预先构建

实测 **~77 µs/call**，比 v3 快约 **1.9×**。

### 第六步：MITM + 素数积（`solve_final.py`）

将 main.py 的 MITM 架构用素数积编码重新实现。核心洞见：素数积可以同时替代 SWAR（上界过滤）和 base-5 code（hash key），`target % prod == 0` 更精确，`target // prod01` 作为查表 key。

默认目标 **~57 µs**，自定义目标均值 **~49 µs**。

### 第七步：完全预计算（`solve_v6.py`）

数学洞察：总搜索空间仅为 12288 种组合（24 排列 × 8×2×4×8 朝向），小到可以在 import 时全部穷举。`solve()` 退化为 O(1) dict 查表。

- 预计算 12288 组合 → 1103 个唯一产品键
- 每个键映射到该产品的所有解（去重后的）
- `solve()` = 一次 `dict.get()`，解包后返回

热路径达到 **~15 µs**（默认目标 ~10 µs），但 import 约 15ms。

### 第八步：融合 main + final（`solve_fusion.py`）

将 main 的轻量 import + PROD_LUT 查表，与 final 的素数积过滤结合。结果：
- import 仅 **1.6ms**（全场最快）
- 冷启动总计 **1.7ms**（import 最快的热路径解法）

### 第九步：零预计算 + 离线生成（`solve_rapid.py` / `solve_ultra.py`）

**rapid**: import 只做 orientations + PROD_LUT（~0.6ms），pairwise 表赖到首次 solve 时现场计算。冷启动总计 **1.2ms**（全场最快）。

**ultra**: 用 `gen_ultra.py` 预先把整个解空间写成 Python dict 字面量（~97KB），import 时 C 层解析器直接构建 dict。import 1.3ms，solve 0.02ms。

### 第十步：最小冷启动 + 热路径缓存 + 正确性修复

**`solve_tiny.py`（由 `gen_tiny.py` 生成）**：把 22 个朝向掩码、88 个（形状×朝向×象限）素数积、24 个排列全部硬编码为字面量，import 时**零计算**，首次 solve 只做一次轻量 MITM。2440 字节源码，import 时间与空模块持平（CPython import 下界），冷启动全场最快。

**`solve_ultra.py`**：`gen_ultra.py` 现在为 `solve()` 生成按 target 记忆化的结果缓存——首次解包后，重复调用退化为 `dict.get` + 外层 list 浅拷贝，纯 Python 热路径 ~0.3–1.6 µs。

**正确性修复（`main.py`）**：原 SWAR 方案用 base-5 编码计数（`e*625 + l*125 + ...`），当某个动物计数 ≥ 5 时 base-5 进位碰撞，会对 1103 个可达目标中的 18 个返回假解（如 `{'E':2,'L':5,'G':1}`）。现改为 4-bit nibble 打包（base 16，`(e<<16)|(l<<12)|(z<<8)|(g<<4)|r`），并对 `cnt<0 / cnt>9` 快速返回空解。全部 1103 个可达目标 + 4000 个随机目标与预计算真值表逐一比对一致。

**`solve_final.py`**：全解缓存增加上限（4096）防止内存无限增长，并注明返回的 list 是浅拷贝、内部 dict 只读共享。

**`test_solvers.py`**：新增 6 个计数 ≥5 的回归用例，并新增“物理解集一致性”检查——把所有 solver 的 assignment 归一化为 4 个象限的 9-bit 掩码集合后必须完全相等（不再只比较解的数量）。

---

## 🔬 完备性与最小值证明（`verify_proof.py`）

独立于所有 solver 的验证脚本（纯按 README 规则重算，约 2 秒）：

```bash
python verify_proof.py
```

| 证明 | 内容 | 结论 |
|:----:|:-----|:-----|
| P1 | 朝向完备性：每个形状的朝向表 = 其完整二面体群 D4 轨道；用轨道-稳定子定理核验 `\|orbit\|×\|stab\|=8` | 8 / 2 / 4 / 8（稳定子 1 / 4 / 2 / 1），共 22 个互不重叠掩码 |
| P2 | 素数编码单射性：唯一分解定理 + `[0..9]^5` 全部 100000 个计数向量暴力验证无碰撞 | `target % prod == 0` 与 `target // prod` 精确无假阳性 |
| P3 | 搜索空间完备性：24 排列 × 512 朝向 = 12288 个放置，独立逐格计数、不依赖素数积 | 12288 个放置两两不同，恰好划分成 1103 个可达目标 |
| P4 | 解集精确性：对全部 1103 个可达目标，11 个 solver 与独立参考的物理解集逐一相等 | 默认目标 13 解，形状分配 2 / 8 / 3 |
| P5 | 极小值事实 | 见下 |

**最小值结论**

- 4 块板镂空数 3+2+2+2 = **9**，任何放置都恰好露出 9 格。默认目标需要 8 只动物，所以每个解必然露出 `9 − 8 = 1` 个空格——**1 是且只能是空格数的最小值**（鸽巢原理，非统计结论）。
- 在全部 12288 个放置上，**最少可见动物数 = 3**（最多 6 个空格），见证：形状顺序 `(0,1,2,3)`、掩码 `(70,40,144,12)`；动物数分布 `[(3,40),(4,412),(5,1732),(6,3736),(7,4144),(8,1996),(9,228)]`。
- 1103 个可达目标中：最少正解数 = **1**（122 个唯一解目标），最大解数 = **78**（目标 `2·3²·5·7·11`）。

---

## 📉 性能下界（`bench_lower_bound.py`）

```bash
python bench_lower_bound.py
```

**查询下界**：`solve(target) -> list[dict]` 至少要做一次 Python 调用 + 消费参数 + 返回已有 list。实测 CPython 3.14 下界：

| 量 | 耗时 |
|:---|:----:|
| `noop()` 空调用 | ~0.10–0.12 µs |
| `arg_ret_const(target)`（调用+参数+返回 list） | ~0.13 µs |
| `dict.get + list[:]`（缓存查表 API 完整下界） | ~0.25 µs |
| `dict -> product`（自定义目标不可省的参数解析） | ~0.9 µs |
| `final` 默认目标（Cython） | ~0.3–0.4 µs = **~2–3× 调用下界** |
| `final` 自定义目标 | ~0.9–1.0 µs = **参数解析下界 + 查表下界** |
| `ultra` / `tiny` 默认目标（纯 Python，缓存） | ~0.3–0.4 µs |
| `ultra` / `tiny` 自定义目标（纯 Python，缓存） | ~1.5–1.6 µs |

自定义目标的额外开销几乎全部是 `dict.items()` 迭代 + 素数幂乘法（参数解析下界），任何接受 dict 的实现都无法省略；默认目标路径已贴近调用下界。

**空间下界**：1103 个可达目标 → 任何 O(1) 全量查表至少需要 1103 个可区分键。`v6._ALL_SOLUTIONS` 与 `ultra._SOLUTIONS` 恰好都是 **1103** 个键（信息量 `log2(1103) = 10.11 bit`），且 1103 个键下共 12288 个打包解对应全部放置，键数达到理论最小。

**冷启动下界**：空模块 import 已是 CPython 的硬下界（本机约 1.5–3 ms，受文件系统/杀软噪声影响）。`tiny` import 与空模块同量级 + 一次 MITM（~0.3–0.5 ms），无任何 import 期计算，已无法再通过减少预计算压缩。

---

## 📊 各版本性能对比

> CPython 3.14 · `flip=True`（旋转+翻转）· best of 3 rounds · `--quick` 模式

### 热路径（steady-state，反复调用）

| 版本 | 文件 | 算法 | 默认目标 | 通用均值 | vs v2 |
|:----:|:----:|:----:|:--------:|:--------:|:-----:|
| v2 | `solve_v2.py` | 素数积 + 全量穷举 | ~26 ms | ~21 ms | 1× |
| v3 | `solve_v3.py` | 预计算积表 + 逐象限剪枝 | ~84 µs | ~70 µs | ~310× |
| main | `main.py` | MITM + SWAR | ~80 µs | ~70 µs | ~310× |
| v4 | `solve_v4.py` | v3 + 位掩码 + 预提取 | ~40 µs | ~36 µs | ~600× |
| v5 | `solve_v5.py` | v4 + PROD_LUT | ~45 µs | ~38 µs | ~570× |
| v6 | `solve_v6.py` | 完全预计算 12288 combo | ~7 µs | ~10 µs | ~2200× |
| fusion | `solve_fusion.py` | MITM + 素数积（平价 import） | ~90 µs | ~85 µs | ~260× |
| rapid | `solve_rapid.py` | 零预计算 + 实时 MITM | ~260 µs | ~237 µs | ~100× |
| ultra | `solve_ultra.py` | 离线预生成 dict 字面量 + 结果缓存 | ~0.3–1.5 µs | ~1.2 µs | ~38000× |
| tiny | `solve_tiny.py` | 硬编码字面量 + 实时 MITM + 结果缓存 | ~0.4–1.6 µs | ~1.1 µs | ~42000× |
| final | `solve_final.py` | MITM + 素数积 + 两级剪枝 + 解缓存 | **~0.3–0.5 µs** | **~0.7 µs** 🏆 | **~63000×** |

> "通用均值" = 7 个不同自定义目标的平均。**最佳热路径选手**：`final`（Cython 下自定义目标均值 ~0.7–1.0µs），受益于全解缓存——经 warmup 后同一目标的重复调用几乎零开销。纯 Python 选手 `ultra` / `tiny` 加缓存后也在同一量级（~1.1–1.2µs）。

### 冷启动（import + 首次 solve 通用目标，subprocess 中位数）

| 版本 | import | 首次 solve | 总计 | 策略 |
|:----:|:------:|:----------:|:----:|:-----|
| v2 | ~6 ms | ~24 ms | ~30 ms | 基准 |
| main | ~2.0 ms | ~0.15 ms | ~2.1 ms | MITM + SWAR |
| v4 / v5 | ~6 ms | ~0.1 ms | ~6 ms | 顺序剪枝 |
| v6 | ~14 ms | ~0.03 ms | ~14 ms | 完整预计算 |
| fusion | ~1.6 ms | ~0.17 ms | ~1.7 ms | MITM + 素数积 |
| final | ~6 ms | ~0.13 ms | ~6 ms | MITM + 两级剪枝 |
| ultra | ~1.3 ms | ~0.02 ms | ~1.4 ms | 离线预生成 |
| tiny | ~1.2 ms | ~0.3–0.5 ms | **~1.6–2.2 ms** 🏆 | **硬编码字面量（零 import 计算）+ 实时 MITM** |
| rapid | ~0.7 ms | ~0.41 ms | ~1.2 ms（旧机） | 零预计算 + 实时 MITM |

> **最佳冷启动选手**：`tiny`（import 与空模块持平，总计 ~ import 下界 + 一次 MITM）。不同机器/文件系统下空模块 import 下界差异较大（本机 1.5–3ms）。

### 版本定位总结

| 场景 | 推荐版本 | 原因 |
|:-----|:--------|:-----|
| 一次性求解（最小冷启动） | `tiny` | import 零计算，总计接近 import 下界 |
| 一次性求解（轻量备选） | `rapid` / `main` | 无生成文件，冷启动接近 |
| 反复调用同一/不同目标 | `final` | Cython 下热路径最快；纯 Python 可用 `ultra`/`tiny` |
| 预计算真值表 / 校验参考 | `ultra` / `v6` | 完整 1103 键映射，O(1) |
| 最佳综合 | `final` + `tiny` | 热路径 `final`，冷启动 `tiny` |

### Cython 编译后

```bash
uv add --dev Cython setuptools wheel
uv run python build_cython.py build_ext --inplace --force
```

编译后的 `.pyd` 扩展模块进一步加速 import 和 solve。含有全解缓存的 `final` 在 Cython 下热路径可降至 **~0.7 µs**（自定义目标均值），反复调用几乎零开销。

---

## 🧪 测试与基准

### 正确性测试

```bash
python test_solvers.py        # 31 个测试用例，交叉验证全部 solver（含物理解集一致性）
python test_solvers.py -v     # 详细输出
python verify_proof.py        # 完备性与最小值证明（独立穷举 + 全部 1103 目标）
```

覆盖内容：31 种目标组合的解数量交叉验证、每个解的素数积验证、各 solver 物理解决方案集合相等性、计数 ≥5 回归（main base-5 bug）、零解目标、最小目标、单动物目标等边界情况。

### 性能基准

```bash
python bench_solvers.py           # 完整基准
python bench_solvers.py --quick   # 快速模式
python bench_lower_bound.py       # 调用下界 / 空间下界 / 冷启动下界
uv run python build_cython.py build_ext --inplace --force  # 编译 Cython 扩展
```

> `solve_tiny.py` / `solve_ultra.py` 故意不加入 Cython 编译列表：`.pyd` 加载开销高于纯 Python 字面量模块，会抵消它们的冷启动优势。

### 各 solver 内置测试

```bash
python solve_v2.py      # v2 自测 + 解展示
python solve_v3.py      # v3 自测
python solve_v4.py      # v4 自测
python solve_v5.py      # v5 自测
python solve_v6.py      # v6 自测
python main.py          # main 自测 + benchmark
python solve_final.py   # final 自测 + benchmark + 解展示
python solve_fusion.py  # fusion 自测
python solve_rapid.py   # rapid 自测
python solve_tiny.py    # tiny 自测 + benchmark
python solve_ultra.py   # ultra 自测 + benchmark
python gen_tiny.py      # 重新生成 solve_tiny.py
python gen_ultra.py     # 重新生成 solve_ultra.py
```

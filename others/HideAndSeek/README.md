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
| ultra | `solve_ultra.py` | 离线预生成 dict 字面量 | ~8 µs | ~14 µs | ~1500× |
| final | `solve_final.py` | MITM + 素数积 + 两级剪枝 + 解缓存 | **~0.7 µs** | **~0.7 µs** 🏆 | **~61000×** |

> "通用均值" = 7 个不同自定义目标的平均。**最佳热路径选手**：`final`（通用均值 ~0.7µs），受益于全解缓存——经 warmup 后同一目标的重复调用几乎零开销。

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
| **rapid** | **~0.7 ms** | ~0.41 ms | **~1.2 ms** 🏆 | **零预计算 + 实时 MITM** |

> **最佳冷启动选手**：`rapid`（总计 ~1.2ms），接近 CPython 模块加载下界。

### 版本定位总结

| 场景 | 推荐版本 | 原因 |
|:-----|:--------|:-----|
| 一次性求解 | `rapid` / `main` | 冷启动最快（1.2ms / 2.1ms） |
| 反复调用同一目标 | `v6` / `ultra` | 热路径最快（~7µs / ~9µs） |
| 反复调用不同目标 | `final` | 通用均值最快（~25µs） |
| 最佳综合 | `final` | 热路径快 + 冷启动可接受 |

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
python test_solvers.py        # 25 个测试用例，交叉验证全部 solver
python test_solvers.py -v     # 详细输出
```

覆盖内容：25 种目标组合的解数量交叉验证、每个解的素数积验证、零解目标、最小目标、单动物目标等边界情况。

### 性能基准

```bash
python bench_solvers.py           # 完整基准
python bench_solvers.py --quick   # 快速模式
uv run python build_cython.py build_ext --inplace --force  # 编译 Cython 扩展
```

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
python solve_ultra.py   # ultra 自测 + benchmark
```

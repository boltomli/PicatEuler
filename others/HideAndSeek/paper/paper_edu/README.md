# 中国科技论文在线（paper.edu.cn）首发论文投稿说明

本目录是论文的中文独立排版版本，使用中国科技论文在线官方中文 LaTeX 模板 `csoarticle.cls` 排版，用于在该平台以“首发论文”形式提交。英文 arXiv 版位于上级目录 `paper/main.tex`，本目录的任何改动都不影响英文版。

## 目录内容

| 文件 | 说明 |
|---|---|
| `main.tex` | 中文版 LaTeX 源文件，自包含：正文、8 个表、1 张图、1 个算法和 20 条参考文献全部内联，不含 `\input` 或 `\include` |
| `README.md` | 本说明 |

以下文件只在本地保留、**不随本仓库分发**（已由 `paper/.gitignore` 忽略）：

- `main.pdf`：本地编译生成的 PDF（24 页，Letter）。
- `csoarticle.cls`、`cso-utf8.def`、`cso-gbk.def`、`csologo.pdf`、`csologo.eps`：中国科技论文在线官方模板包 `latex_v1.0.zip` 中的文件，版权归平台与原作者所有。

本地编译前，请从平台“投稿”页下载官方中文 LaTeX 模板包 `latex_v1.0.zip`，把上述 5 个模板文件复制到本目录。

官方 `cso-utf8.def` 需要一处本地修改才能复现本稿排版（英文标题、作者、单位、摘要、关键词改用 `\rmfamily` 并调整字号与行距，修复英文单词粘连；中文部分不变）：

```diff
@@ -18,12 +18,12 @@
     {\raggedright \textbf{摘要：}\kaishu        \cso@abstractCHN    \par}
     {\raggedright \textbf{关键词：}\kaishu      \cso@keywordCHN     \par}
     {\raggedright \textbf{中图分类号：}         \cso@cateidCHN      \par}
-    \smallskip
-    {\centering   \zihao{2}\heiti               \cso@titleENG       \par}
+    \vspace{1pt}
+    {\centering   \fontsize{18}{20}\selectfont\rmfamily \cso@titleENG       \par}
     {\centering   \zihao{-4}                    \cso@authorENG      \par}
-    {\centering   \kaishu                       \cso@affiliationENG \par}
-    {\raggedright \textbf{Abstract:  }\kaishu   \cso@abstractENG    \par}
-    {\raggedright \textbf{Key words: }\kaishu   \cso@keywordENG     \par}
+    {\centering   \fontsize{9}{11}\selectfont\rmfamily \cso@affiliationENG \par}
+    {\raggedright \fontsize{9}{9.9}\selectfont\rmfamily \textbf{Abstract:  } \cso@abstractENG    \par}
+    {\raggedright \fontsize{9}{11.2}\selectfont\rmfamily \textbf{Key words: } \cso@keywordENG     \par}
     \bigskip{}
```

## 本地编译

要求：TeX Live（含 `ctex`/`ctexart`、`fancyhdr`、`hyperref`、`geometry`、`graphicx`、`amsmath`/`amssymb`/`amsthm`、`booktabs`、`tabularx`、`array`、`enumitem`、`algorithm`、`algpseudocode`、`tikz`、`pgfplots`、`float`、`url`）。必须用 **XeLaTeX** 编译两遍，使交叉引用与文献编号稳定：

```powershell
xelatex -interaction=nonstopmode -file-line-error -output-directory='<路径>\paper\paper_edu' '<路径>\paper\paper_edu\main.tex'
xelatex -interaction=nonstopmode -file-line-error -output-directory='<路径>\paper\paper_edu' '<路径>\paper\paper_edu\main.tex'
```

在 PowerShell 中请使用字面完整路径，不要用变量拼 `-output-directory`（曾因此找不到 `csoarticle.cls`）。此前（移除作者邮箱之前）的编译结果：退出码 0，24 页；日志无 undefined citation/reference 或 LaTeX Error，仅 1 处 2.13 pt 的轻微 overfull hbox（`main.tex:294`，表 2 `tab:human` 的 `tabularx` 末尾），不影响阅读；字体全部嵌入。从 `main.tex` 的作者简介中移除邮箱后未重新生成 PDF，提交前请按上述命令重新编译核对页数与脚注。

## 平台投稿流程要点（2026-12-19 查阅官方页面）

- **注册**：流程页与站点导航提供“快速注册”；注册和登录在站内完成，邮箱类型要求以注册页实际字段为准。作者使用个人邮箱注册（邮箱地址不写入本仓库），若注册页限制机构邮箱，需联系编辑部确认。
- **模板**：官方提供 Word 中英文、LaTeX 中英文四套模板；本稿使用官方中文 LaTeX 模板（`latex_v1.0.zip`，不随仓库分发）。
- **提交**：登录后进入“投稿”页，选择首发论文，填写学科、语种等信息并上传论文。除论文外，可选上传代表图片与开放数据。
- **版权协议**：提交后系统生成“版权协议”，需认真阅读并在线签署；未签署协议的论文会被系统自动退回。
- **审核发布**：一般 3 个工作日左右给出初审结果；初审通过后 7 个工作日内（自最后一次提交日算起）正式发布。
- **首发性质**：网络公示性质、非正式发表，之后可再投正式刊物；平台只保留非专有信息网络传播权。发布后可提交勘误表或修改稿。
- **引用格式**（官方）：论文作者. 论文题目[EB/OL]. 北京：中国科技论文在线[发布日期]. http://获取和访问路径。**官方流程未承诺 DOI**；若必须要有 DOI，需要另投 HEP Preprint、国家预印本平台等。
- **编辑部**：首发论文编辑室，电话 010-62514688（邮箱见官方流程页）。

来源：
- 中国科技论文在线首页 <https://www.paper.edu.cn/>
- 首发论文投稿流程 <https://www.paper.edu.cn/releasepaper/process.shtml>
- 首发论文模板使用帮助 <https://paper.edu.cn/releasepaper/help.shtml>

## 投稿时可复制填写的元数据

- **中文题目**：多重集目标中途相遇搜索的素数积提升：精确性、消融与局限
- **英文题目**：Prime-Product Lifting for Multiset-Target Meet-in-the-Middle Search: Exactness, Ablations, and Limits
- **作者**：Song Li（独立研究者 / Independent Researcher）
- **通信作者**：Song Li，ORCID 0009-0001-2286-7524，主页 <https://github.com/boltomli>（邮箱按平台投稿表单要求单独填写，不写入本仓库）
- **中文关键词**：计算机软件与理论；素数积编码；多重集约束；中途相遇搜索；精确覆盖
- **英文关键词**：Computer software and theory; Prime-product encoding; Multiset constraints; Meet-in-the-middle search; Exact cover
- **中图分类号**：TP301.6
- **建议学科**：计算机科学与技术 → 计算机软件与理论（与第一关键词一致；平台学科列表需登录投稿页查看，此处为建议，以实际列表为准）
- **代码与数据**：<https://github.com/boltomli/PicatEuler/tree/master/others/HideAndSeek>
- **摘要**：见 `main.tex` 的 `\abstractCHN`、`\abstractENG`，或从本地编译的 `main.pdf` 第 1 页复制

## 投稿前需要作者本人确认或补充的事项

1. **作者简介与单位信息**：官方 Word 模板示例要求作者简介包含出生年份、性别、职称，单位要求“学院，城市 邮编”；帮助页说明第一作者和通信作者的作者简介为必填，通信作者的地址、电话用于邮寄星级证明且不会公开。本稿作者简介为“Song Li，独立研究者，主要研究方向：组合搜索算法、精确编码与可复现性评估。通信作者：Song Li；ORCID: 0009-0001-2286-7524；主页: https://github.com/boltomli。”；邮箱需在平台表单中单独填写，不写入本仓库。未填写出生年份、性别、职称、城市、邮编、电话，因为无法从现有资料确知，也不能编造。若投稿表单或编辑要求这些项，请由作者本人补充真实信息；如保持独立研究者身份，可向编辑部说明没有机构地址。
2. **中图分类号**：`TP301.6` 为常规判断，尚未逐项对照《中国图书馆分类法》官方类目表，请核对后再提交。
3. **第一关键词**：模板要求“第一个关键词为该文内容所属二级学科名称”，当前用“计算机软件与理论”（二级学科代码 081202），英文对应“Computer software and theory”；请确认与稿件所属学科一致。
4. **中英文摘要对应**：平台帮助要求中英文摘要、关键词对应一致。英文摘要为压缩版（约 950 字符），中文摘要约 327 个汉字、含数字与单位约 406 字、含标点约 445 字符；目的、方法、结果、局限、结论五项要点一一对应，但不是逐句对译；中文摘要略高于模板建议的 200～400 字。如编辑部严格要求逐句一致或压缩字数，可再调整。
5. **版权协议**：提交后在线签署。
6. **与英文 arXiv 版的关系**：两版核心数字与结论一致（12,288 个合法摆放；1,103 个可达目标；未缓存中位延迟 80.8/98.0/158.2/750.3 µs；配对中位比 1.22×/1.94×/9.06×；默认目标 218/156；每侧 336 个半配置；中位键宽 16/21/25 bit；最大键 53,805,675）。中国科技论文在线属首发公示性质，不影响后续向 arXiv 或正式期刊投稿。

## 已完成的核对

- **结构与交叉引用**：34 个 `\label`；29 个去重后的 ref 目标全部有定义（共 63 处 `\ref`/`\eqref`）；20 个 `\cite` 键全部有对应 `\bibitem`，且 20 条文献全部被引用；PDF 文本中无 `??`。
- **排版规模**：24 页，8 个表（表 1–8），1 张图（图 1），1 个算法（算法 1，位于第 7 页，`[H]` 固定不浮动），20 条按首次引用顺序编号并带 `[J]`/`[M]`/`[C]`/`[EB/OL]` 类型标记的参考文献。
- **编译**：在本地放入官方模板文件后，用 XeLaTeX 对 `main.tex` 编译两遍，退出码 0，24 页，无 undefined refs/citations，日志仅有上述 1 处轻微 overfull；PDF 与官方模板文件均不随仓库分发。
- **页面抽查**：此前渲染检查第 1、2、7、9、13、17、23、24 页：标题页中英文标题、摘要、关键词、基金与作者简介脚注完整落在第 1 页；第 2 页起为“0 引言”；算法 1、表 4、参考文献与附录均正常。移除邮箱只改动了作者简介脚注文本，未重新生成 PDF。

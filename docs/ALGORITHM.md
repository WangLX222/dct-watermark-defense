# 算法原理与参考文献

本文档详细描述 `dctwm`（提交实现 `submission/blank.py` + 课程题包公共框架 `backend/code/defense-backend.py`）采用的 **DCT 中频扩频零比特图像水印** 的嵌入与盲检测原理、评价指标、复杂度分析，并列出所引用的论文与标准文献。

## 1. 问题定义与威胁模型

- **目标**：在 RGB 图像中嵌入不可见水印，使图像在经历 JPEG 有损压缩、缩放、高斯模糊、加性噪声、亮度变化和裁剪等常见处理后，检测器仍能以较高置信度判断水印是否存在。
- **水印类型**：零比特（zero-bit）水印，只携带"是否含有水印"这一位信息（1 bit 存在性），不编码额外载荷。
- **盲检测**：检测端不需要原始宿主图像，只需待测图像与公开/私有的扩频密钥参数。
- **不可感知性约束**：嵌入后的峰值信噪比（PSNR）保持在约 46 dB 左右、结构相似度（SSIM）接近 1，视觉上难以察觉。
- **评测口径**：以 ROC-AUC 衡量正样本（嵌入图）与负样本（原图）检测分数的可分性，AUC = 0.5 为随机水平，1.0 为完全可分。

## 2. 算法总体流程

```text
嵌入（defense）:
  RGB → YCbCr（仅取亮度 Y）
      → 8×8 分块 DCT-II（正交归一化）
      → 计算每块交流（AC）能量 → 自适应强度 scale
      → 主频带 8 个中频系数 + 辅助频带 4 个同阶中频系数 加性扩频
      → 逆 DCT → 写回 Y 通道 → YCbCr → RGB → 截断到 uint8

检测（detect）:
  RGB → YCbCr（Y）→ 8×8 分块 DCT
      → 主频带逐块归一化相关 c_b^(main) 与辅助频带 c_b^(ext)
      → 聚合 Z 统计量 z = 0.82·z_main + 0.18·z_ext
      → p = 0.5·(1 + erf(z / (3√2))) ∈ [0, 1]
```

## 3. 颜色空间转换

嵌入只修改亮度通道 Y，避免色度失真。采用 BT.601 系数 [18]：

\[
Y = 0.299R + 0.587G + 0.114B,\quad
C_b = -0.168736R - 0.331264G + 0.5B + 128,
\]
\[
C_r = 0.5R - 0.418688G - 0.081312B + 128.
\]

逆变换：

\[
R = Y + 1.402 C_r',\quad G = Y - 0.344136 C_b' - 0.714136 C_r',\quad B = Y + 1.772 C_b',
\]

其中 \(C_b' = C_b - 128,\; C_r' = C_r - 128\)。计算全程使用 `float32`，最后截断到 \([0,255]\) 并转为 `uint8`。

## 4. 分块 DCT 与频带选择

### 4.1 8×8 正交 DCT-II

将亮度图按 \(8\times 8\) 分块（不足整除部分补零，逆变换时按原图尺寸裁回），对每块做正交归一化 DCT-II [3]：

\[
F(u,v) = c(u)c(v)\sum_{x=0}^{7}\sum_{y=0}^{7} f(x,y)\cos\frac{(2x+1)u\pi}{16}\cos\frac{(2y+1)v\pi}{16},
\]

其中 \(c(0)=\sqrt{1/8}\)，\(c(k)=\sqrt{2/8}\;(k>0)\)。`scipy.fft.dctn(..., type=2, norm='ortho')` 给出同一变换。

### 4.2 频带位置

- **主频带 `SELECTED`（8 个中频系数）**：\((1,2),(2,1),(2,2),(1,3),(3,1),(2,3),(3,2),(3,3)\)；
- **辅助频带 `_EXTRA_POS`（4 个同阶中频位置）**：\((0,2),(2,0),(0,3),(3,0)\)。

选择依据：

1. **避开直流与极低频**：\((0,0)\)、\((0,1)\)、\((1,0)\)、\((1,1)\) 承载块内主要能量，修改它们易产生块效应并破坏视觉质量；
2. **避开极高频**：高频系数在 JPEG 量化表中步长很大，最易被压缩抹除；
3. **中频折中**：对 JPEG 量化相对不敏感，同时人眼掩蔽效应允许适度修改 [4][6]；
4. **同阶协同**：辅助频带位置与主频带阶次相近（\(u+v\in\{2,3\}\)），在 0.9× 缩放与轻度模糊后仍能保留部分相关能量，用于补偿主频带的翻转损失。

### 4.3 伪随机扩频序列

使用固定随机种子 `SEED = 20240607` 调用 `numpy.random.RandomState(SEED).rand(K) < 0.5`，将布尔值映射为 \(\{-1,+1\}\) 得到长度为 \(K=8\) 的主扩频码 \(p_k\)；辅助频带码为 \(p^{ext}=[1,-1,-1,1]\)。扩频水印思想源自 Cox 等 [1] 与 Bender 等 [2]：用与宿主信号近似不相关的伪随机序列调制系数，检测端以相关运算完成匹配滤波。

## 5. 嵌入算法

### 5.1 局部能量自适应强度

对每个 \(8\times8\) 块，令交流系数向量为 \(\mathbf{a}\)（将 DC 系数 \((0,0)\) 置零），定义块能量与全图平均能量：

\[
E_b = \sqrt{\sum_{u,v\ne(0,0)} F_b(u,v)^2} + 10^{-6},\qquad
\bar E = \frac{1}{N_b}\sum_{b=1}^{N_b} E_b,
\]
\[
s_b = \operatorname{clip}\left(\frac{E_b}{\bar E},\, 0.25,\, 2.5\right).
\]

纹理复杂、能量高的块可承受更大改动，平滑块则自动减弱，符合人眼视觉掩蔽特性 [4][7]。

### 5.2 主频带（带宿主反相干扰消除的加性扩频）

设基准强度 \(\alpha = 2.0\)（`ALPHA`），主频带实际强度 \(\alpha_{main} = 1.15\alpha = 2.3\)。对主频带第 \(k\) 个位置 \((r,c)\)，记宿主系数为 \(x = F_b(r,c)\)，目标步长为 \(t_k = \alpha_{main}\, s_b\)：

\[
x' = x + p_k t_k + \delta,\qquad
\delta =
\begin{cases}
\operatorname{clip}(-0.35\,x,\,-1.5t_k,\,1.5t_k), & x\,p_k < 0,\\
0, & x\,p_k \ge 0.
\end{cases}
\]

**原理**：检测统计量依赖 \(x' p_k\) 的符号与幅度。若宿主系数与扩频码反相（\(x p_k < 0\)），其原本会抵消水印相关；额外施加最多 35% 的反向削弱（并限制在 \(\pm1.5 t_k\) 内）可显著提高系数翻转成功率，从而提升检测信噪比；同时对单系数改动幅度设上限以保证 PSNR/SSIM 质量。

### 5.3 辅助频带（抗缩放/模糊的低强度嵌入）

辅助频带强度 \(\alpha_{extra} = 0.75\alpha = 1.5\)，步长 \(t_k^{ext} = \alpha_{extra} s_b\)：

\[
x' = x + p^{ext}_k t^{ext}_k + \delta_{ext},\qquad
\delta_{ext} = \operatorname{clip}\big(\mathbb{1}[x\,p^{ext}_k<0]\cdot(-0.25x),\,-t^{ext}_k,\,t^{ext}_k\big).
\]

辅助频带强度更低，对视觉质量影响很小，但在 JPEG、缩放和模糊后仍保留部分相关性，作为主频带的补充证据。

### 5.4 重建图像

修改后的 DCT 系数经 8×8 逆 DCT-II 重建亮度 \(\tilde Y\)，与原始 \(C_b,C_r\) 合并转回 RGB，逐像素截断到 \([0,255]\) 并四舍五入为 `uint8`，得到输出图像。

## 6. 检测算法

### 6.1 逐块归一化相关

对待测图像的每个 \(8\times8\) 块，取对应频带的系数向量 \(\mathbf{y}\in\mathbb{R}^{K}\) 与扩频码 \(\mathbf{p}\in\{-1,+1\}^{K}\)，计算归一化相关：

\[
c_b = \frac{\sum_{k=1}^{K} y_k p_k}{\sqrt{\sum_{k=1}^{K} y_k^2}\,\sqrt{K} + 10^{-6}} \in [-1,1].
\]

若块内系数与扩频码同向，则 \(c_b\) 为正；纯自然图像中系数近似零均值、与 PN 码不相关，\(c_b\) 在 0 附近波动。

### 6.2 统计量聚合

设总块数 \(N_b\)，主频带与辅助频带的块相关均值分别为 \(\bar c_{main}\)、\(\bar c_{ext}\)，则

\[
z_{main} = \bar c_{main}\sqrt{K_{main} N_b},\qquad
z_{ext} = \bar c_{ext}\sqrt{K_{ext} N_b},
\]
\[
z = 0.82\,z_{main} + 0.18\,z_{ext}.
\]

在无水印的零假设下 \(z\) 近似服从标准正态 \(\mathcal{N}(0,1)\)；含水印时 \(z\) 显著右移。权重 0.82/0.18 让主频带主导判决，同时用辅助频带在压缩/模糊后提供稳定补偿。

### 6.3 概率映射

\[
p = \frac{1}{2}\left(1 + \operatorname{erf}\!\left(\frac{z}{3\sqrt{2}}\right)\right) \in [0,1].
\]

其中 \(\operatorname{erf}\) 采用 Abramowitz & Stegun 7.1.26 多项式近似 [15]（数值稳定，只依赖 NumPy 向量运算）。与直接使用 \(\Phi(z)\)（相当于分母为 \(\sqrt{2}\)）相比，将缩放因子放大为 \(3\sqrt{2}\) 放缓了 S 曲线斜率，避免 \(z>6\) 时 `float32` 输出全部饱和为 1.0，从而在高置信区间仍保持样本间排序区分度，直接提升 ROC-AUC。由于映射关于 \(z=0\) 对称，输出以 0.5 为中心，评测采用 AUC 等排序指标而非固定 0.5 阈值。

## 7. 评价指标

### 7.1 PSNR

\[
\operatorname{PSNR} = 10\log_{10}\frac{255^2}{\operatorname{MSE}},\qquad
\operatorname{MSE} = \frac{1}{3HW}\sum_{c=1}^{3}\sum_{i=1}^{H}\sum_{j=1}^{W}\left(I_{c,i,j} - \tilde I_{c,i,j}\right)^2.
\]

### 7.2 SSIM

按 Wang 等 [14]，在亮度通道上用 \(\sigma=1.5\) 的高斯窗计算局部均值 \(\mu_x,\mu_y\)、方差 \(\sigma_x^2,\sigma_y^2\) 与协方差 \(\sigma_{xy}\)：

\[
\operatorname{SSIM}(x,y) = \frac{(2\mu_x\mu_y + C_1)(2\sigma_{xy}+C_2)}{(\mu_x^2+\mu_y^2+C_1)(\sigma_x^2+\sigma_y^2+C_2)},
\]

其中 \(C_1=(0.01\cdot 255)^2,\; C_2=(0.03\cdot 255)^2\)，取全图所有像素 SSIM 图的均值作为整图 SSIM。

### 7.3 ROC-AUC 与 TPR@FPR

设正样本分数 \(\{s_i^+\}_{i=1}^{m}\)、负样本分数 \(\{s_j^-\}_{j=1}^{n}\)，ROC-AUC 采用 Mann–Whitney 秩和统计量：

\[
\operatorname{AUC} = \frac{\sum_{i=1}^{m}\operatorname{rank}(s_i^+) - \frac{m(m+1)}{2}}{mn},
\]

并列分数取平均秩。阈值扫描时 \(\operatorname{TPR}(t)=\frac{1}{m}\sum_i\mathbb{1}[s_i^+\ge t]\)，\(\operatorname{FPR}(t)=\frac{1}{n}\sum_j\mathbb{1}[s_j^-\ge t]\)；`TPR@FPR≤5%` 表示在所有 FPR 不超过 0.05 的阈值点中可达到的最大 TPR。

## 8. 复杂度与超参数

| 项目 | 取值 / 复杂度 |
|---|---|
| 分块大小 `BLOCK` | 8 |
| 基准强度 `ALPHA` | 2.0（主频带有效 2.3，辅助频带有效 1.5） |
| 扩频种子 `SEED` | 20240607 |
| 主/辅频带系数个数 | 8 / 4 |
| 强度缩放范围 | clip(块 AC 能量 / 全图平均能量, 0.25, 2.5) |
| 嵌入时间复杂度 | \(O(HW\log 8)\)（逐块 8×8 DCT） |
| 检测时间复杂度 | \(O(HW\log 8)\)，无训练、无迭代 |
| 额外内存 | 与输入图像同阶（系数数组） |

## 9. 鲁棒性分析与局限

1. **JPEG 压缩**：中频系数在 JPEG 量化表下步长适中，q≥50 时仍保留一定相关性（实测 AUC 约 0.8）；质量过低（q<30）时高频量化会导致检测性能显著下降 [6][10]。
2. **缩放与几何同步**：0.9× 缩放会引入块网格错位与插值平滑，辅助频带可部分补偿但仍是最薄弱环节之一（实测 AUC 约 0.77）；可通过多尺度网格搜索或同步模板进一步增强。
3. **高斯模糊/加性噪声**：低频分量保留较好，实测 AUC 仍为 1.0；强噪声下信噪比随 σ 增大而下降。
4. **零比特容量**：不携带额外比特载荷；若需载荷通信可扩展为正交扩频码组或 QIM 量化索引调制 [6][9]。
5. **密钥安全**：`SEED` 与频带位置为公开参数时攻击者可做针对性消除（如共谋攻击、Oracle 攻击）；实际部署应使用私有种子并保密 [12][13]。
6. **未覆盖攻击**：旋转、强裁剪、打印扫描、非线性几何变形未纳入默认评测电池，可借助 `dctwm.attacks` 扩展。

## 10. 可复现性

- 随机性仅来自固定种子 `SEED=20240607` 与攻击模块中可配置的 `seed` 参数，所有实验可确定性复现；
- 复现命令：`python -m dctwm benchmark`、`python -m dctwm demo`、`python -m unittest discover -s tests`；
- 环境：Python 3.11、numpy 1.26.4、scipy 1.15.1、Pillow 13.0.0（见 `requirements.txt` / `environment.yml`）。

## 参考文献

[1] Cox I J, Kilian J, Leighton F T, Shamoon T. Secure spread spectrum watermarking for multimedia[J]. IEEE Transactions on Image Processing, 1997, 6(12): 1673–1687.

[2] Bender W, Gruhl D, Morimoto N, Lu A. Techniques for data hiding[J]. IBM Systems Journal, 1996, 35(3/4): 313–336.

[3] Ahmed N, Natarajan T, Rao K R. Discrete cosine transform[J]. IEEE Transactions on Computers, 1974, C-23(1): 90–93.

[4] Huang J, Shi Y Q. Adaptive image watermarking scheme based on visual masking[J]. Electronics Letters, 1998, 34(8): 748–750.

[5] Huang J, Shi Y Q, Shi Y. Embedding image watermarks in DC components[J]. IEEE Transactions on Circuits and Systems for Video Technology, 2000, 10(6): 974–979.

[6] Piva A, Barni M, Bartolini F, Cappellini V. DCT-domain watermarking techniques for still images: Detector performance analysis and a new structure[J]. IEEE Transactions on Image Processing, 2000, 9(1): 55–68.

[7] Barni M, Bartolini F, Cappellini V, Piva A. Improved wavelet-based watermarking through pixel-wise masking[J]. IEEE Transactions on Image Processing, 2001, 10(5): 783–791.

[8] Hartung F, Girod B. Watermarking of uncompressed and compressed video[J]. Signal Processing, 1998, 66(3): 283–301.

[9] Moulin P, Koetter R. Data-hiding codes[J]. Proceedings of the IEEE, 2005, 93(12): 2083–2126.

[10] Voloshynovskiy S, Pereira S, Iquise V, Pun T. Attack modelling: Towards a second generation watermarking benchmark[J]. Signal Processing, 2001, 81(6): 1177–1214.

[11] Pereira S, Voloshynovskiy S, Madueño M, Marchand-Maillet S, Pun T. Second generation benchmarking and application oriented evaluation[C]//Information Hiding (IH 2001), Lecture Notes in Computer Science, vol. 2137. Berlin: Springer, 2001: 340–353.

[12] Petitcolas F A P, Anderson R J, Kuhn M G. Attacks on copyright marking systems[C]//Information Hiding (IH 1998), Lecture Notes in Computer Science, vol. 1525. Berlin: Springer, 1998: 218–238.

[13] Craver S, Memon N, Yeo B L, Yeung M M. Can invisible watermarks resolve rightful ownerships?[C]//Proceedings of SPIE 3022, Storage and Retrieval for Image and Video Databases V. 1997: 310–321.

[14] Wang Z, Bovik A C, Sheikh H R, Simoncelli E P. Image quality assessment: From error visibility to structural similarity[J]. IEEE Transactions on Image Processing, 2004, 13(4): 600–612.

[15] Abramowitz M, Stegun I A. Handbook of Mathematical Functions with Formulas, Graphs, and Mathematical Tables[M]. Washington D.C.: National Bureau of Standards, 1964. (Applied Mathematics Series 55, 式 7.1.26)

[16] Cox I J, Miller M L, Bloom J A, Fridrich J, Kalker T. Digital Watermarking and Steganography[M]. 2nd ed. Burlington: Morgan Kaufmann, 2007.

[17] ITU-T. Information technology – Digital compression and coding of continuous-tone still images: Requirements and guidelines: ITU-T Recommendation T.81 | ISO/IEC 10918-1[S]. Geneva: ITU, 1992.

[18] ITU-R. Studio encoding parameters of digital television for standard 4:3 and wide-screen 16:9 aspect ratios: ITU-R Recommendation BT.601-7[S]. Geneva: ITU, 2011.
# 安全测试与代码审计报告

- 生成时间：2026-12-17T21:19:11+08:00
- 扫描工具：`tools/security_scan.py`（静态规则扫描，可一键复现）
- 扫描范围：26 个独立开发源码文件，共 4095 行
- **结论：通过（PASS）** —— 命中规则数：0

## 1. 审计目标与方法

对应申报书「四、安全测试」要求：确认项目中没有人为故意植入的恶意代码（后门、外联、远程控制、数据窃取等）。
扫描器逐行匹配动态代码执行、系统命令执行、网络访问、不安全反序列化、编码混淆、原生内存调用与破坏性文件操作等规则；
纯注释行不参与匹配（注释不可执行）。

## 2. 扫描规则

| 规则编号 | 级别 | 类别 | 检测模式说明 |
|---|---|---|---|
| EXEC-001 | HIGH | 动态代码执行 | eval() 可执行任意字符串代码 |
| EXEC-002 | HIGH | 动态代码执行 | exec() 可执行任意代码对象 |
| EXEC-003 | HIGH | 动态代码执行 | compile() 动态编译代码 |
| EXEC-004 | HIGH | 动态导入 | __import__() 动态导入模块 |
| CMD-001 | HIGH | 系统命令执行 | 启动外部进程/命令 |
| NET-001 | HIGH | 网络访问 | 网络套接字/HTTP 客户端 |
| DEC-001 | MEDIUM | 反序列化 | 不安全的反序列化调用 |
| ENC-001 | MEDIUM | 混淆/编码 | 编码解码（可能用于隐藏载荷） |
| NAT-001 | MEDIUM | 原生内存/动态库 | 原生内存或动态库调用 |
| FS-001 | LOW | 破坏性文件操作 | 删除文件/目录 |

## 3. 扫描结果

所有规则均 **0 命中**：未发现动态代码执行、系统命令执行、网络外联、不安全反序列化、编码混淆、原生动态库调用或破坏性文件删除等模式。

## 4. 人工复核要点

1. **无网络外联**：`dctwm/` 全部代码只依赖 `numpy`、`scipy`、`Pillow` 与 Python 标准库的 `hashlib`/`importlib`/`json`/`csv`/`pathlib` 等本地模块，不发起任何网络请求。
2. **无动态代码执行**：独立开发代码中没有 `eval` / `exec` / `compile` / `__import__`；唯一的模块合成入口是课程题包提供的 `judge_runtime.py`（`exec` 固定本地源码 `backend/code/defense-backend.py` 与 `submission/blank.py`，不接受任何外部输入），其完整内容与 SHA-256 见下表。
3. **无持久化驻留**：不写注册表、不创建自启动项、不修改系统目录；写文件仅限用户显式指定的输出目录（`outputs/`、`docs/` 或命令行参数路径）。
4. **无权重反序列化风险**：本题为纯算法实现，不加载任何外部模型权重或 pickle 文件。
5. **输入校验**：`dctwm.runtime.validate_rgb_image` 对输入图像类型、形状、尺寸做严格校验，非法输入抛出显式异常而非静默执行。
6. **依赖来源**：依赖均为 PyPI / conda-forge 官方发行版（见 `requirements.txt` 与 `environment.yml`），版本固定。

### 课程题包提供文件（不参与独立开发代码扫描）

| 文件 | 行数 | SHA-256 | 说明 |
|---|---:|---|---|
| `backend/code/defense-backend.py` | 94 | `64596c9a3d6899faf4c061dad51a57c7c1c1df0f69b26bba176209105cfcd7e0` | 课程题包提供的 DCT/YCbCr/erf 公共框架 |
| `backend/code/dataset.py` | 16 | `d2e8db84e134085039baa4f489bf2cc1eaf880c1731efd72b28f86138560c8fe` | 课程题包提供的练习数据加载器 |
| `judge_runtime.py` | 11 | `09b2564de01a425ce7ef93f391e95cb093f1906986e2dfcc4bd20da6ae7c6b5c` | 课程题包提供的模块合成运行时（exec 后端与提交源码） |

## 5. 已扫描文件清单（SHA-256）

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `dctwm/__init__.py` | 41 | `96c1466d38e9bd13e3effef2c06d352450bdb11f577ade656da303af73ea7d36` |
| `dctwm/__main__.py` | 7 | `493459f1fd7d591a941d654c02a521ff9113336987444736370bd539454b0e0d` |
| `dctwm/_version.py` | 4 | `1d3f0cf0c52ffc9c4d3153bf8d38ba06d8c1fe5e8b7845192b7c547bf664fa0c` |
| `dctwm/api.py` | 38 | `f60c17b937f8cc7d897c353fae411b60cf416ea63ec9bb580be223a6f1c4e4c9` |
| `dctwm/application.py` | 169 | `46458c28229cce9c974f5a8a54802ce0861eff48551ba46b15fb71de1b6d2767` |
| `dctwm/attacks.py` | 308 | `96f7d91dab6fce3db13a026c69b6b20311f4a4dcfe5726237eb4c50fef1510c7` |
| `dctwm/batch.py` | 104 | `2df496729695edf65a201afbc2d2f2232f66babfff94a84cc548ae1202b6ee4c` |
| `dctwm/benchmark.py` | 315 | `dbfa92c760f159b796be9da408a74faa209f7afa8b1f47a23029838995e924f0` |
| `dctwm/cli.py` | 338 | `99d43f57e27dd0745035a6e10f1388e10f344f0802dcd0cd6536dae98d0ca593` |
| `dctwm/data.py` | 164 | `e6fd96e6d1350f580d20c4da5d4ab4d96e7cc864c1b1e4a99a05e43ca5842d7d` |
| `dctwm/interactive.py` | 139 | `88b43a155942b3f21426de02d9e211c062d2b8447048b3ae82e710f6b4accf76` |
| `dctwm/metrics.py` | 249 | `dc45c1ba7045832d2b7a3243ab1966d918d322fdba2f985ceadb8fabee2e6035` |
| `dctwm/report.py` | 98 | `80a7e7dcffe3d01e83c5eee7b2c7acf4c197bc3ae0be3dd811b19f95a3494b7e` |
| `dctwm/runtime.py` | 334 | `7f9e90008c4f899e27535217ef9e760c8d931ac85bfcda976f9c8da6ff8eac35` |
| `dctwm/visualize.py` | 255 | `86ff2807b83d0c498b950e01c9cbf7625dc2a408d121bbba2ec98b69ecfa0b5a` |
| `evaluate.py` | 91 | `02d33f3ccfd4179c1831ade4cd0617358564078e1d671de95a6358619b540eba` |
| `submission/blank.py` | 105 | `fd39a323746e40b859623790db03b20f93850c96ea875d10d803302e893744dd` |
| `tools/count_loc.py` | 270 | `d875e3821b21398718f1be85abf9df64e94f83e02aca29bf1e74e06f9432b501` |
| `tools/make_screenshots.py` | 338 | `a3ae5cb41dacd97214333ece478cd4a8025fd33c09ca0d0ab1390ef8af59242f` |
| `tests/test_attacks.py` | 124 | `782d25cc22a00196d07f499dad6318a5bf2ddc0c4ac5eebe7205f51cd44fdbf7` |
| `tests/test_batch_visualize.py` | 92 | `06e58f6012b07e66ab267f9e077688bf25f142dc38edf1d8c825897c92f73c9d` |
| `tests/test_benchmark.py` | 108 | `4102c7d3286100f07569d472523421bd49147c71133283b8cb550178024c172c` |
| `tests/test_cli.py` | 133 | `6622c2dbf5c6b0a24c1da7c9045937c9798086a999f873b3da33fc7354cf4c15` |
| `tests/test_engine.py` | 93 | `924b924daff157fd846a2eddc23dab3dd446fb3684e9e6fb8d6712234f6f52d1` |
| `tests/test_metrics.py` | 105 | `ee6404586319d328b572b4f993627342b407260950066b6cb0404542cca7d3bb` |
| `examples/third_party_usage.py` | 73 | `89acebe5ba65e14626cc01ea644506c7d837d3b363588f11230044ac8dec422c` |

## 6. 局限性

本报告为基于规则表的静态扫描与人工复核，能够覆盖常见后门与恶意行为模式，但不能形式化证明代码完全无误；
建议结合代码评审与可复现构建（`environment.yml` + `requirements.txt`）一起使用。

# 第 262 轮交接与 DPS 续训

已有该私有仓库的读取权限即可复现。使用各自的账号下载文件，队友版笔记本无需连接个人网盘或提供 GitHub 令牌。

## 文件和校验

- [ArkCoach-Focus-262.zip](https://github.com/honghantang666-debug/ArkCoach/releases/download/focus-262-20261229/ArkCoach-Focus-262.zip) 是 108,699,322 字节的完整训练包。包含六网状态、优化器、权重规格、日志和逐局 CSV。[备用下载页](https://github.com/honghantang666-debug/ArkCoach/releases/tag/focus-262-20261229)中的 Source code 对应归档分支。
- [ArkCoach-Focus-262.ipynb](../notebooks/ArkCoach-Focus-262.ipynb) 点击 GitHub 的 Download raw file 保存。笔记本内已包含完整训练逻辑。
- 可选离线核对。把 ZIP 放进本机仓库的 `models/`，在仓库根目录执行 `python training/verify_focus.py`，也可以在命令后附 ZIP 路径。Python 3.10 以上，标准库即可。脚本只读检查摘要、六份检查点、教师指纹、更新席位和记录一致性，不加载模型。预期结果为 262 轮、1,048 局、196 局专项记录。

**SHA-256**

```text
50d4911d3782485efe7d0b672acab0c7411e707c4db2333d3ade5d495eb77504
```

## 队友第一次运行

1. 打开 Google Colab，选择「文件 → 上传笔记本」，打开上面的 ipynb。新建 CPU 运行时，用左侧文件面板将 ZIP 原名上传到 `/content`，无需解压。
2. 运行 ①。先核对存档摘要，再下载并编译 [AlphaArk 固定版本](https://github.com/Archettto/alpha-ark/tree/2a00ecae07a66c2b671e52a5b47cd98fc1d7e527)，核对经济 v0.3.2 与站位 v0.2.0。需要联网、Git、Rust、PyTorch、NumPy 和 requests。缺少兼容 Rust 时会安装工具链。
3. 运行 ②。默认 30 分钟，可调 MINUTES，沿用原专项累计十小时上限。确认起点为 262。第一轮完成后应显示 263 轮、累计 1,052 局。检查 `stacks.csv` 的种子 84620000–84620003 对应四行，确认奖励版本为 `r14_dps_log_v2`，新增实际伤害、秒数、DPS 和奖励列。旧行标为 `legacy_share`，缺失的计时留空。
4. 每次完整更新后保存 `/content/ArkCoach-Focus-Team/focus-resume.zip`。结束或断开前手动下载该文件和同目录下的 `stacks.csv`。同一运行时可再次执行 ②。换运行时先上传原始 ZIP 并运行 ①，再创建上述目录并上传自己的 `focus-resume.zip`，最后执行 ②。只加载可信断点。生成的 `focus-results.zip` 可能含尚未用于更新的局，续训用 resume 文件。
5. 训练进度各自独立。同一起点可能重复使用相同种子，汇总前请按起点、配置、种子去重。不要提交个人网盘内容、Colab 输出或凭据。

## 奖励口径

每个 Boss 阶段的个人 DPS 等于该席对 Boss 的实际伤害除以该阶段全场战斗秒数。胜利计至击杀帧，失败计至战斗结束。未进入的阶段计零。上报异常时长会停止更新。每席独立计算生存分。引擎只给活着进入 R14 的席位写入 `faLp`，该席即使未击杀 Boss 也能获得 5 分。提前淘汰的席位总分为 0。团队通关和伤害占比仅用于复盘。

每场 Boss 的个人目标 DPS 暂定为该场共享血量 ÷ 标准战斗秒数 ÷ 4。标准时间取引擎的 levelTime，缺省使用 overtimeAfterReal。R14 和隐藏战分别计算达标率，避免把实际击杀时间带入目标值。

```text
x = 个人实际 DPS / 该阶段目标 DPS
f(x) = x                  当 0 ≤ x ≤ 1
f(x) = 1 + 0.25 × ln(x)   当 x > 1
存活至 R14 的奖励 = 5 + 5 × (0.3 × f(x_R14) + 0.7 × f(x_隐藏))
```

两阶段均达标得 10 分，均为目标的两倍得约 10.87 分。PPO 保留统一缩放，关闭二次对数压缩。逐局表新增个人存活标记、两阶段目标与达标率、生存分和 DPS 分。以上权重仍待实战校准。历史 196 局缺少分阶段秒数，不能用伤害占比反算 DPS。团队版与 [Drive 续训脚本](../training/ark10_v2.py) 使用相同引擎补丁和训练奖励。后者供已有 Drive 存档和准备单元的原环境使用，会挂载网盘并轮换备份。新成员直接使用上面的独立笔记本。

---

# 历史版本 · 第 213 轮六策略实验

## 下载并检查

从 [Six 预发布页](https://github.com/honghantang666-debug/ArkCoach/releases/tag/six-213-20261228) 下载 `ArkCoach-Six-results-20261228-2100-JST.zip`。附件大小 108,252,480 字节，包含训练日志、六个带优化器状态的检查点、推理权重和规格。GitHub 登录权限由各人独立管理。无需个人 Drive、聊天记录或他人的令牌。

在 main 仓库根目录，将 ZIP 放到 models 目录再执行以下命令。Python 3.10 以上即可，无需 PyTorch。

```bash
python training/verify_six.py
```

也可把 ZIP 的完整路径作为第一个参数。脚本先核对 SHA-256，再核查 ZIP 完整性、六份状态的轮次、教师固定、每轮学生更新集合与最后 24 对普通交叉评估。验证通过会显示 213 轮和 852 局。摘要如下。

```text
fa77c54169cd020f367a4aef6d7dd8d0d2fb16576614db1da9a4f6d7f507f68b
```

## 在 Google Colab 续训

1. 从 main 下载 [ArkCoach-Six.ipynb](../notebooks/ArkCoach-Six.ipynb)，在 Colab 选择“文件 → 上传笔记本”，使用新 CPU 运行时。通过文件面板把原封不动的 ZIP 上传至 `/content`，保留原名。无需把仓库权限授予 Colab。
2. ① 从 [AlphaArk 指定提交](https://github.com/Archettto/alpha-ark/tree/2a00ecae07a66c2b671e52a5b47cd98fc1d7e527) 获取源码和数据补丁，按固定摘要核对 v0.3.2 经济权重与 v0.2.0 站位权重。如需要会从官方来源安装 Rust。依赖外网、Git、Cargo、PyTorch、NumPy、requests 和 psutil。
3. ② 验证网络并测试原始四席。③ 读取存档，逐网核对第 213 轮、参数有效性与上游版本。若已有同名训练目录，先保存工作，再换新运行时。不要删除正在训练的目录。
4. ④ 对独立引擎打补丁并编译。⑤ 设定新增分钟数，默认 30 分钟。期望首次续训显示恢复 213，下一轮为 214。完成一轮后核对累计局数是否变为 856。若截止时尚未完成一轮，程序回退到最后完整存档。
5. 在文件面板打开 `/content/ArkCoach-Six/`，及时下载 `ArkCoach-Six-resume.zip`，限时结束后也可下载 `ArkCoach-Six-results.zip`。同一运行时再次执行⑤可继续。运行时断开后临时文件可能丢失。该入口固定验证原始 213 轮快照，后续快照要另存并更新核验参数。

[原始代码](../notebooks/ArkCoach-Six-original.ipynb) 保留历史 Colab 的 ①②⑥⑦⑧ 格。训练截至 2026-12-28 21:00 JST，适合比对实现。新入口仅调整准备、恢复与计时，保留六策略的决策、奖励、轮换和评估逻辑。

## 查阅其他实验

- [Duo](../notebooks/ArkCoach-Duo.ipynb) 与 [AlphaArk](../notebooks/ArkCoach-AlphaArk.ipynb) 分别是早期两席学习、两席冻结和四策略 PPO 实验。不要混用检查点。
- [Growth](../notebooks/ArkCoach-Growth-6h.ipynb) 用相同开局比较首步差异直到终局。[试跑记录](../experiments/baselines) 保留早期结果。
- [首步排序脚本](../training/ArkCoach-Train.mjs) 放到 [Stronghold-Protocol 固定源码](https://github.com/sganggs/Stronghold-Protocol/tree/8c3c6696019b86a3c2340ff0382a557762913ea2) 根目录，使用 Node.js 22 或 24。示例见文件开头。早期 Colab 笔记本中有个人 Drive 挂载选项，Six 不依赖它。
- 解压 [数据包](../data/ArkCoach_训练数据_20261227.zip)，在解压目录执行 `python 读取示例.py`。数据来源、缺失掩码、模式限制与授权见包内 README 和 schema.json。数据与社区资料保留原有署名和非商业研究限制。上游扩展保留原有 GPL-3.0-or-later 声明。

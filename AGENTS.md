# ArkCoach 协作说明

- 先读 README.md 和 PROGRESS.md。实验从 main 分支开始，使用独立分支和 Pull Request。不要把 snapshots/six-213 合入 main。
- 用中文解释新增代码的意图和训练假设。注明模拟器提交、权重版本、种子、席位、训练和评估划分。新增结果附复核命令。
- 改训练入口后检查笔记本语法与固定上游补丁。使用原始附件执行 python training/verify_six.py。实际运行与静态校验分开记。
- 不提交令牌、本机配置、私人录像、Colab 输出或个人路径。训练快照作为带摘要的独立预发布附件保存。
- 研究变更不需要改 RELEASE.md。客户端正式发布会触发 Windows 更新，按 README 的维护流程单独处理。

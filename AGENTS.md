# 这个仓库是项目主控 V3.2 的安装包

用户询问用法时，先看 [README.md](README.md) 和 [快速上手.md](快速上手.md)。一般只需展示与当前问题相关的步骤。项目内使用的 `AGENTS.md` 模板在 [skills/project-init/assets/project/](skills/project-init/assets/project/AGENTS.md)。

用户要求安装时，先核对目标用户、Python 和安装位置，使用根目录的 `install.py`。可用 `--dry-run` 预览，安装后用 `--check` 检查。保留同名技能和已有知识库。分别说明文件校验、Codex 是否识别、浏览器依赖和桌面聊天工具的可用情况。如只要求检查或说明，保持只读。

首次启动请引导用户在实际项目目录中使用 `$project-start`，可直接引用快速上手中的启动示例。安装行为不包含新建聊天、开启项目、发布到 GitHub 或安装外部软件的授权。

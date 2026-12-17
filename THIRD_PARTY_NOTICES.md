# 随附资料与第三方许可

本便携包将项目主控与可单独调用的技能、仅供查阅的专项资料分开放置。下表列出随附的第三方内容及对应的许可文本。各目录中的版权与许可声明随源码一起保留。

## 独立技能

| 目录 | 来源与本包内容 | 原许可 |
| --- | --- | --- |
| [grill-me](skills/grill-me/) | 参照 [Matt Pocock 的 skills](https://github.com/mattpocock/skills) 的本地 Codex 适配版，含入口和界面提示。未确认该适配版对应的上游提交 | [MIT](skills/grill-me/LICENSE) |
| [awesome-design-md](skills/awesome-design-md/) | 本地 Codex 入口和索引，随附 [VoltAgent 的 134 份设计参考](https://github.com/VoltAgent/awesome-design-md/tree/7bbe41f49bf73c902d5825b4374976c3be3f3f62) | [MIT](skills/awesome-design-md/LICENSE) |
| [agent-browser](skills/agent-browser/) | 按本地版本保留的 [Vercel Labs agent-browser](https://github.com/vercel-labs/agent-browser) 入口。相对 npm 0.34.0 上游入口调整了简介与引导文字。随附该版本 npm 包中的 LICENSE，未打包命令行程序、Chrome 或配置 | [Apache-2.0](skills/agent-browser/LICENSE) |

上述三个入口来自本地已使用的版本。源文件校验值见 [skills.sha256.json](skills.sha256.json)。第三方品牌名称只用于标示来源或作为设计参考。实现自己的产品时请使用自己的名称、标志和内容。

## 专项资料

| 目录 | 上游仓库及提交 | 原许可 |
| --- | --- | --- |
| [shadcn](addons/shadcn/) | [shadcn-ui/ui · a934a52](https://github.com/shadcn-ui/ui/tree/a934a52d241f9c6648a153680ea52bd13eb924a1/skills/shadcn) | [MIT](addons/shadcn/LICENSE.md) |
| [小程序开发](addons/miniprogram-development/) | [TencentCloudBase/CloudBase-AI-Toolkit · 83906b8](https://github.com/TencentCloudBase/CloudBase-AI-Toolkit/tree/83906b8b301c2d44db9f6ca12c8ad833e2d37d54/config/.claude/skills/miniprogram-development) | [MIT](addons/miniprogram-development/LICENSE.md) |
| [grill-with-docs](addons/grill-with-docs/) | [mattpocock/skills · 0cf239c](https://github.com/mattpocock/skills/tree/0cf239c83ccd814b53e8d526dd7bef0e9a49aca3/skills/engineering/grill-with-docs)，另含相关的 grilling 与 domain-modeling 参考 | [MIT](addons/grill-with-docs/LICENSE) |
| [LLM Wiki](addons/llm-wiki/) | [noaul/llm-wiki · a970435](https://github.com/noaul/llm-wiki/tree/a970435ee35e16d1ea21d3dc34fe29361098ae96) | [MIT](addons/llm-wiki/LICENSE) |

专项资料的上游位置、提交标识和逐文件 SHA-256 记录在 [addons/sources.json](addons/sources.json)。各自的许可对应相应的第三方内容。本清单没有代替仓库维护者为其他原创文件选择许可证。

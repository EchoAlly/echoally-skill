# EchoAlly Skill

[English](README.md)

在外部 AI 中读取 EchoAlly 的记录卡片、待办、已保存发言人和个人简报，将讨论结果保存为备忘或待办。每个连接可使用的工具由其授权范围决定。

## 连接账号

在 EchoAlly App 的 AI 连接页创建密钥并复制当前环境的 MCP 地址。默认地址为 `https://dev.ichunzhen.cn/mcp`。选择 OAuth 后，仅在 **EchoAlly 自己的网页** 输入密钥，勾选需要的权限。请勿在聊天、命令或仓库中粘贴密钥。App 支持按客户端断开 OAuth 授权。轮换密钥也会让基于旧密钥的连接失效。 如果之前连接过旧域名，请改用新地址并重新授权。

| 使用端 | 安装与连接 |
| --- | --- |
| Claude Code | 依次执行 `/plugin marketplace add EchoAlly/echoally-skill`、`/plugin install echoally@echoally-skills`。插件已配置默认 MCP，打开 `/mcp` 完成授权。 |
| Codex | 用 Skill 安装器安装本仓库的 `skills/echoally`。执行 `codex mcp add echoally --url https://dev.ichunzhen.cn/mcp`，按提示完成授权。需要重新登录时执行 `codex mcp login echoally`。 |
| WorkBuddy | 在「技能 → 添加技能 → 上传技能」导入下方的技能 ZIP。可在支持的工作区添加 Streamable HTTP 连接器，填 App 提供的 URL 并使用个人 OAuth，也可使用本地调用方式。[腾讯云安装说明](https://www.tencentcloud.com/document/product/1316/84503) |
| 豆包工作 | 在工作模式启动任务，通过「插件·技能·伙伴」导入本地技能，或让工作模式安装本仓库的 `skills/echoally`。使用工作区已有的远程连接器或配置下方的本地调用方式，再新建任务启用。[火山引擎工作模式说明](https://docs.volcengine.com/docs/agent-toolkit/agent-auto-install-guide?lang=zh) |
| ChatGPT | 网页端打开 Plugins，在加号菜单选择 Add custom MCP server，填写 App 地址，选择 OAuth 并授权。可用范围取决于工作区设置。[OpenAI 接入说明](https://developers.openai.com/plugins/deploy/connect-chatgpt) |
| Claude | 在 Customize → Connectors 添加自定义 Web 连接器，填写 App 地址，选择 OAuth 自动注册并连接。受管理的组织可由管理员先添加连接器。[Claude 接入说明](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp) |

可执行安装任务的桌面 AI 也可以从这句话开始：

> 请从 https://github.com/EchoAlly/echoally-skill 安装 skills/echoally，连接我的 EchoAlly 账户，并列出当前可用工具。

如果 App 展示其他环境地址，请在命令中替换 URL。Claude Code 使用自定义环境时，将技能目录复制到 `~/.claude/skills/`，再用 `claude mcp add --transport http --scope user echoally <APP_MCP_URL>` 添加该环境。Codex 如需为只读授权新增待办写权限，可按需申请，例如 `codex mcp login echoally --scopes todos:read,todos:write`。

## 执行 Agent 任务

在 EchoAlly App 的「设置 → 帮助与支持 → Agent 任务」创建任务。可在「执行 Agent」中选择已授权的宿主连接，例如 Codex、WorkBuddy、TRAE 或 Claude Code，也可保留「任意已授权 Agent」。宿主须通过原生 MCP OAuth 获得任务权限才会出现。

手动运行时授权 `agent_tasks:execute`，再对 Agent 说「执行下一条 EchoAlly Agent 任务」。定时运行时为任务打开「允许定时领取」，使用授权了 `agent_tasks:scheduled_execute` 的专用连接。测试阶段在宿主中配置**每 5 分钟**检查一次。每轮最多可领 5 条，分别回传 Markdown，手机端在对应的任务详情查看。

> 使用 EchoAlly Skill 在定时连接上领取一批任务，领取数量以本宿主可并行执行的数量为准。收到空队列或忙碌回执就结束。执行完成后将 Markdown 分别回传到各自的任务和执行记录。

任务请求确认时，在 App 的原任务详情查看具体动作并批准或拒绝。原 Agent 下次领取时会按决定继续，并把结果附到原任务。在宿主设置频率或暂停计划。指定的宿主断开授权时，任务仍留在待领取列表，可在 App 改派。

### 交付文件

在支持此功能的 App 创建或指派任务时，开启「允许回传文件」，写明需要交付的内容。例如「请交付最终报告 PDF，并附一段摘要」。定时批量执行时，每个任务单独核对附件和回执。交付后可从任务详情或 AI 工作区查看成品。

需要原生 OAuth、已开放文件工具的服务端和能安全处理上传凭证的宿主。使用可选 Python 辅助脚本时，宿主应独立配置 `ECHOALLY_MCP_URL`，与 OAuth 连接使用同一可信 HTTPS 部署。脚本只计算指定文件的元数据，并用单文件短时凭证向该部署上传，不读取 App 密钥。操作顺序见[交付流程](skills/echoally/SKILL.md#deliver-files-for-one-attempt)。类型和额度以每条领取回执为准。旧服务继续支持 Markdown，必须交文件但宿主不支持上传时将报告中断。

## 检查更新

对 Agent 说「检查 EchoAlly Skill 更新」。支持本地 Python 的 Agent 在前台使用时可每天检查一次 [最新正式版](https://github.com/EchoAlly/echoally-skill/releases/latest)。检查只读取公开版本信息，不安装文件，不领取任务。可要求 Agent 跳过自动检查。

- **本地目录** — 对 Agent 说「检查并更新 EchoAlly Skill，保留授权，更新后检查文件回传能力」。从 0.5.0 起，在 Skill 目录运行 `python3 scripts/check_update.py` 可检查更新。确认后用 `python3 scripts/check_update.py --install X.Y.Z` 指定最新正式版号。安装器校验 GitHub 的 SHA-256 和包内容，在技能目录之外保留旧版，替换后校验失败会恢复。可用 `--rollback X.Y.Z` 恢复已备份版本。
- **首次从 0.4.0 升级或 ZIP 导入** — 下载 Release 中的 `echoally-skill-vX.Y.Z.zip` 和同名 `.sha256` 文件，用 `shasum -a 256 -c 文件名.sha256` 校验。备份旧目录后替换整个 `echoally` 文件夹，或在 Agent 中重新导入 ZIP。
- **Claude Code 插件** — 执行 `claude plugin update echoally@echoally-skills`。

更新后重新打开会话，检查版本和当前 OAuth 连接的工具列表，保留原 MCP 配置、授权及定时任务。可把 MCP `tools/list` 的 result 对象通过标准输入传给 `python3 scripts/check_update.py --tools`。只传工具名称和输入结构，不传凭据。工具可见只说明服务器提供此能力，交付仍需要宿主支持安全上传和任务明确允许。

## 本地技能包和密钥

在仓库根目录执行 `git archive --format=zip --prefix=echoally/ HEAD:skills/echoally -o echoally.zip`，即可生成上述 ZIP。支持本地目录的客户端也可直接导入完整的 `skills/echoally`。

对于支持执行 Python 3 的本地桌面技能，在宿主的私密环境变量或凭据管理器内配置 `ECHOALLY_API_KEY`，再启动新任务。App 密钥可使用常规数据工具。Agent 任务工具需要通过原生 MCP OAuth 连接单独授权。其他部署使用 `ECHOALLY_MCP_URL` 指定 App 显示的 HTTPS 地址。在已安装的技能目录执行 `python3 scripts/echoally.py list` 验证连接。Codex 原生 MCP 也支持通过环境变量获取密钥，使用 `codex mcp add echoally --url https://dev.ichunzhen.cn/mcp --bearer-token-env-var ECHOALLY_API_KEY` 配置。

待办支持执行时段和独立截止时间。浏览器 OAuth 用户需要另行授予 `records:write` 才能编辑现有记录正文。

## 验证

先试「列出我最近三张 EchoAlly 记录卡片」，再试「把刚才的结论保存为 EchoAlly 备忘，告诉我保存后的 ID」。本地测试命令为 `python3 -m unittest discover -s tests -v`，使用临时 HTTPS 服务和测试密钥，需要系统可执行 `openssl`。

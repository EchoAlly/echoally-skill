# EchoAlly Skill

[中文安装说明](README.zh-CN.md)

Connect your AI assistant to your EchoAlly account to read record cards, saved speakers, to-dos and personal context. Save an AI-generated conclusion as a memo or turn a decision into a to-do. The hosted service advertises the tools allowed by your connection.

## Connect

Open AI connections in the EchoAlly App and create a key. Use the **MCP URL shown in the App** for your deployment. The default is `https://dev.ichunzhen.cn/mcp`. For OAuth connections, enter the key on the **EchoAlly authorization page** and select the permissions you want. Keep your key out of chats, commands and Git. Disconnect an OAuth client individually in the App. Rotating the App key also invalidates connections authorized by that key. If you previously authorized the old endpoint, reconnect from the new URL and complete OAuth again.

| Client | Installation |
| --- | --- |
| Codex | Install `skills/echoally` from this repository with the skill installer. Run `codex mcp add echoally --url https://dev.ichunzhen.cn/mcp` then `codex mcp login echoally` if prompted. |
| Claude Code | Run `/plugin marketplace add EchoAlly/echoally-skill` then `/plugin install echoally@echoally-skills`. The plugin includes the default remote MCP URL. Open `/mcp` to authenticate. |
| WorkBuddy | Open Skills → Add skill → Upload skill and import the skill ZIP described below. Use your workspace's custom Streamable HTTP connector with the App URL and per-user OAuth where available, or configure the local runner. [Tencent skill guide](https://www.tencentcloud.com/document/product/1316/84503) |
| Doubao Work | Start a Work task and import the local skill under 插件·技能·伙伴, or have Work mode install the `skills/echoally` folder. Use an available remote connector or configure the local runner. Start a new task after installation. [Local skills guide](https://docs.volcengine.com/docs/agent-toolkit/agent-auto-install-guide?lang=zh) |
| ChatGPT | On the web choose Plugins → + → Add custom MCP server. Enter the App URL, select OAuth and finish connecting. Workspace policy controls availability. [OpenAI guide](https://developers.openai.com/plugins/deploy/connect-chatgpt) |
| Claude | Choose Customize → Connectors → Add a custom web connector and enter the App URL. Choose OAuth auto-registration if offered, then Connect. In managed workspaces an admin may need to add the connector first. [Claude guide](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp) |

For a different deployment in Claude Code, install the skill folder under `~/.claude/skills/` and register its endpoint with `claude mcp add --transport http --scope user echoally <APP_MCP_URL>` instead of installing the bundled plugin. Use the same URL substitution for Codex. To request write access on a read-only Codex OAuth grant, reauthorize with the scopes you need, for example `codex mcp login echoally --scopes todos:read,todos:write`.

For a GitHub-capable desktop assistant, a single installation request is sufficient to start setup:

> Install skills/echoally from https://github.com/EchoAlly/echoally-skill, connect it to my EchoAlly account and show the available tools.

## Run Agent tasks

Create a task in EchoAlly → Settings → Help & Support → Agent tasks. Select an authorized host under Executing agent, or leave it available to any authorized host. A host appears after you grant it task access over native MCP OAuth.

For an interactive run, authorize `agent_tasks:execute` and say “Run the next EchoAlly Agent task.” For scheduled runs, enable scheduled pickup on the task and use a separate host OAuth connection with `agent_tasks:scheduled_execute`. In the test environment, set the host cadence to every **5 minutes**. A scheduled run can claim up to five tasks and returns each Markdown result separately.

> Use the EchoAlly skill to claim a batch on the scheduled connection. Choose a batch size the host can execute in parallel. Stop when the scheduled queue is empty or busy. Submit each Markdown result to the task and attempt that produced it.

When an action needs confirmation, open the task in the App and approve or reject the specific action. The same Agent picks up the original task again and returns the result there. Pause the plan from the scheduled host. A task assigned to a disconnected host stays pending until that host is available or you change its assignment in the App.

### Return a file

In a compatible App, allow file return for the task and specify the deliverables, for example “Return the finished report as a PDF and include a one-paragraph summary.” For scheduled batches, return only the requested outputs to their own tasks. In both modes, check the attachment receipt in the task detail or open the product in AI workspace.

This needs native OAuth, server file tools, and a host that can handle private file uploads. On a Python host using the optional helper, configure `ECHOALLY_MCP_URL` independently to the same trusted HTTPS endpoint as the OAuth connection. The helper computes the selected file's metadata and uploads only to the matching deployment using a single-file ticket. It never needs your App key. See [the delivery workflow](skills/echoally/SKILL.md#deliver-files-for-one-attempt). Supported types and limits come from each individual claim. Older services still accept Markdown. A host lacking upload support reports an interruption for a required file.

## Update

Ask your agent to check for EchoAlly Skill updates. Local Python hosts can check the [latest stable release](https://github.com/EchoAlly/echoally-skill/releases/latest) once per day during foreground use. Ask your agent to skip automatic checks to opt out. A check never installs files or claims work.

- **Local folder** — Ask the agent to check and update EchoAlly Skill, preserve its connection and verify file tools. Starting in 0.5.0, run `python3 scripts/check_update.py` in the skill folder to check. After approval run `python3 scripts/check_update.py --install X.Y.Z` with the exact latest release. The updater verifies the GitHub SHA-256 and package, backs up the old installation outside the skills folder and restores it if activation fails. Use `--rollback X.Y.Z` to restore a saved version.
- **First upgrade from 0.4.0 or ZIP import** — Download `echoally-skill-vX.Y.Z.zip` and its `.sha256` file from Releases. Verify with `shasum -a 256 -c FILENAME.sha256`. Back up and replace the full `echoally` folder or reimport the ZIP.
- **Claude Code marketplace** — Run `claude plugin update echoally@echoally-skills`.

Reopen the session, keep existing MCP settings, grants and schedules, and verify the version and native OAuth tools. Optionally pipe the MCP tools/list result into `python3 scripts/check_update.py --tools` using tool names and input schemas only. Advertised tools still require a capable host and per-task consent.

## Local skill package and private key configuration

From the repository root, run `git archive --format=zip --prefix=echoally/ HEAD:skills/echoally -o echoally.zip` and import that ZIP where the host supports local skill packages. It includes the optional Python 3 runner for desktop hosts with command execution. It can also be installed by copying the entire `skills/echoally` directory into the host's skill directory.

For the runner, configure `ECHOALLY_API_KEY` privately in the host's environment or secret manager before starting a task. An App key grants the standard data tools. Agent task tools require a native MCP OAuth connection with the corresponding task scope. For another deployment, set `ECHOALLY_MCP_URL` to the HTTPS URL displayed by that App. The runner never follows redirects. From the installed skill folder run `python3 scripts/echoally.py list` to verify the connection. In a native Codex setup you can select key authentication directly with `codex mcp add echoally --url https://dev.ichunzhen.cn/mcp --bearer-token-env-var ECHOALLY_API_KEY`.

Tasks support a scheduled start and end as well as an independent deadline. Editing existing record Markdown over OAuth requires the separate `records:write` permission.

## Try it

- “Show my three most recent EchoAlly record cards, with their titles.”
- “Use the records and open to-dos I shared to prepare a brief for today's project meeting.”
- “Save that conclusion to EchoAlly as a memo and give me its ID.”

Run the local runner tests with `python3 -m unittest discover -s tests -v` (requires OpenSSL on PATH). Tests use a temporary HTTPS server and a dummy key.

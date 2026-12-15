# 18 连接本机 Codex

同一台电脑上，使用同一份用户配置的 Codex 会话和子代理共用 `codex` 身份。Claude Code 和 Claude Desktop 各自保留原来的身份。三者能读到共同记忆，私有记忆仍受权限限制。

## 两条连接

- 用户目录下的 `.codex/config.toml` 注册了 `amber`。Codex 用 Python 启动 `scripts/desktop_bridge.py codex`，由桥接程序读取专用令牌。配置文件里没有密钥。
- `.codex/hooks.json` 的 `UserPromptSubmit` 调用 `scripts/hook_client.py codex`。在 Codex CLI 用 `/hooks` 审阅并信任后，每次提交的提示会转给本机记忆服务器。相关记忆会随上下文进入模型。没有接入 Claude 的会话结束审阅。

## 怎么检查

在新会话里请主代理和子代理分别用 amber 的 timeline 查一个未来日期。需要时按提示批准读取。自动回忆可在控制窗口的回忆记录里查看 `codex` 条目。没有提示钩子的消息无法核实原话，写入可能进入收件箱或被拒绝。

## 怎么撤销

运行 `codex mcp remove amber`，再从用户的 `.codex/hooks.json` 中只移除调用 `hook_client.py codex` 的条目。重新启动 Codex。如要吊销令牌，由本人在项目目录执行 `python -m amber_memory token-revoke codex` 并在本机确认。保留两个 Claude 身份和共享服务。

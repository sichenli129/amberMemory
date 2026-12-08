# 15 连接 Claude 桌面版聊天（Claude Desktop chat）

日期：2026-12-06

## 一句话

现在 Claude 桌面版的「聊天」也能读你的 amber 记忆了：它会在需要时调用 `recall` 和 `timeline`。
只在你这台笔记本上有效，不经过互联网。

## 为什么要一个「桥」（desktop_bridge.py）

- 记忆服务器说的是 HTTP（`http://127.0.0.1:47330/mcp`），而且每个请求都要带 app 的 token。
- 桌面版聊天只会启动「本地程序」，通过 stdin/stdout 说 MCP（写在 `claude_desktop_config.json` 里）。
  它没法自己给本地 HTTP 服务器加 token。
- 桌面版里的「custom connector（自定义连接器）」是从 Anthropic 的云端去连的，云端看不到你的 127.0.0.1，所以这次不用它。
- 所以写了一个很小的程序：一边收桌面版的消息，一边转给服务器，再把回答送回去。
  只用 Python 标准库，token 从运行目录的 `client_tokens/claude-desktop.token` 读，不写进任何配置文件。

## 和 Claude Code 有什么不同

| | Claude Code | 桌面版聊天 |
|---|---|---|
| 每句话自动加相关记忆（hook） | 有 | 没有：Claude 自己决定调用 `recall` |
| 存新记忆（remember） | 可以（引用你打的原话） | 不行：没有 hook，服务器看不到你的原话，会回答 "NOT saved" |
| 申请删除（forget） | 可以，等你批准 | 可以，等你批准 |

这是故意的：「只有你亲手打的字才能当证据」这条规则不放松。以后要不要给桌面版开放「只进收件箱」的写入，是你来决定的设计问题。

## 你要做的（在笔记本上）

1. `git pull` 拿到新代码。
2. 用 conda 的 Python 运行：`python scripts/setup_claude_desktop.py`，每一步都会先问你。
   第 1 步建 token 时会要你输入控制台验证码。
3. 可选：把它打印的那段说明贴到桌面版 Settings > Profile 的个人偏好里。
4. 从托盘完全退出 Claude 桌面版，再打开。新聊天的工具菜单里应该出现 `amber`。
5. 撤销：`python scripts/setup_claude_desktop.py --remove`。

## 怎么验证的

- `tests/test_desktop_bridge.py`：用 MCP 官方库的 stdio 客户端（和桌面版一样的方式）启动桥，连一个真的测试服务器，
  `recall` 能找到记忆、看不到别的 app 的私有记忆、`remember` 被拒绝；服务器没开、token 错误时都有清楚的错误信息。
- 还没有在你的真实桌面版里试过：这一步要你在笔记本上做。

## 更新 2026-12-08：桌面版聊天也能「提议」存记忆了

你在桌面版里让 Claude 记住健身计划，被拒绝了两次。原因不是图片，也不是全角冒号：

- `remember` 要拿 `quote` 去和「暂存区」里你最近打的字比对。
- 暂存区只由 Claude Code 的 hook 填。桌面版聊天没有 hook，服务器从来看不到你在那里打的字，所以永远比对不上。

你选了方案 A，现在的规则：

1. **没有 hook 的 app**（最近没有通过 hook 送来任何消息，比如桌面版聊天）：`remember` / `update_fact`
   一律进你的收件箱，标记为 `unverified`（引用没法验证），证据就是 Claude 给的那句引用。
   **永远不会直接写入**，要你在控制界面里看一眼「这真是我说的吗」再批准。
2. **有 hook 的 app**（Claude Code）：和以前一样严格，引用对不上就拒绝。
3. 顺便修了一个小问题：以前引用会在「所有 app」的暂存消息里找，现在只在**同一个 app** 自己的消息里找。
   桌面版不能再借用你在 Claude Code 里打的字。

还是会拒绝的情况：没给引用、引用太短（少于 4 个字）、引用或内容里像有密码等秘密。

小副作用：Claude Code 刚开、还没送出第一条消息之前，它也算「没有 hook」，那时的写入会进收件箱。实际上几乎不会发生，因为每条消息都会先经过 hook。

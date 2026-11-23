# 09 · M2：记忆服务器和 hook（代码写好了，等你来装）

> 写给 十分 看的笔记。日期：2026-11-18。状态：**代码完成、测试全过（679 个）**；还没在你的 Claude Code 里真正装上。第 4 节是你要做的步骤。
>
> 给 agent 看的：`../design/milestones/M2_as_built.md`，以及 `../amber_memory/server/CONNECT.md`。

---

## 0. 一句话

现在有了一个 **一直开着的记忆服务器**，Claude Code 可以通过它 **每句话都过一遍 Router**，也可以自己调用 `recall`（回忆）和 `timeline`（时间线）两个工具。都只读，不写。

---

## 1. 做了什么

| 部分 | 做什么 |
|---|---|
| 记忆服务器 | 只听 `127.0.0.1:47330`；一个线程拿着数据库和模型；模型只加载一次 |
| 每句话的 hook | 你按回车后，一个小脚本把你的话交给服务器；服务器跑 Router 和搜索，把找到的记忆交回给 Claude；出任何问题都 **不挡你的话** |
| 两个读工具 | `recall`：Claude 自己想查时用；`timeline`：查某段时间发生了什么 |
| 通行证（token） | 每个 App 一个；文件里只存它的“指纹”（哈希），不存本身；**从来不打印出来** |
| 新命令 | `token-new` / `token-revoke` / `tokens`、`project-off` / `project-on`、`server-status` |
| 安装脚本 | `scripts/setup_claude_code.py`（接上 Claude Code，每一步先给你看、问你）和 `scripts/install_autostart.ps1`（开机自启） |

话题 3 定的四个细节都做了：

- **追问：** Router 只看你 **这一句** 决定搜不搜（“哈哈哈”还是不搜），但搜的时候把 **上一句也带上**，所以“那她呢？”知道“她”是谁。
- **不重复：** 同一次会话里，一条记忆只加一次。
- **到处都开，单个项目可以关：** `project-off 文件夹`。
- **看得见：** 加了记忆时会显示“🧠 amber memory: 2 memories added”（这一行在 Claude Code 里能不能显示，要装上以后才知道）。

---

## 2. 量出来的数字（真模型、虚构数据、在临时文件夹里）

| | 结果 |
|---|---|
| 闲聊（“哈哈哈”）多花的时间 | 大约 **0.4 秒** |
| 问关于你的事 | 大约 **0.9 秒**；10 个问题 **10 个** 都找到了记忆 |
| 写代码的消息（25 条） | 只有 **1 条** 加了记忆（“写一个每晚备份文件夹的脚本”），其他 24 条什么都没加 |

**老实说：**

- 设计里定的目标是：闲聊 0.1 秒以内，搜索 1 秒以内。**搜索达到了（勉强），闲聊没达到。** 原因：每句话都要启动一次 Python，光这一步在 Windows 上就要约 0.24 秒。
- 以后可以试 Claude Code 的另一种 hook（`http` 类型，不用启动 Python）。但我还没确认你装的 Claude Code 版本支不支持，所以先用稳的那种。
- 写代码时几乎不加记忆，这是好事：说明那个“门槛”在起作用，不会往每句代码问题里塞你的私事。

---

## 3. 一个要你知道的限制（给 M3 的）

服务器的通行证，你电脑上运行的程序都能读到，**包括 Claude 自己的命令行**。所以 Claude **如果故意的话**，可以自己假装成 hook，把一句“你说过的话”塞进服务器的内存里。

- **M2 里这没有害处：** 现在什么都不写。
- **M3 要小心：** M3 的规则是“记忆必须引用你真实打过的字”。这条规则能挡住 **意外和被网页骗**，挡不住 **Claude 故意写代码**。这就是你在设计文档第 3 题接受的那个“老实话”。

---

## 4. 你要做的事（按顺序，大约 10 分钟）

全部在 `C:\amberMemory` 里做：

```text
cd C:\amberMemory
```

**第 1 步：选模型**（以前下载过，不用重新下）

```text
C:\CSstuff\Minicoda3\python.exe -m amber_memory embedder-use local-qwen3-0.6b
```

**第 2 步：手写 10–20 条记忆**。新建一个文本文件，比如 `C:\amberData\my_notes.txt`（放在数据文件夹里，不要放进代码仓库），一行一条：

```text
我对青霉素过敏
我在 NTU 读硕士
[2026-11-09] 我在滨海湾跑了十公里
```

然后：

```text
C:\CSstuff\Minicoda3\python.exe -m amber_memory add --file C:\amberData\my_notes.txt
C:\CSstuff\Minicoda3\python.exe -m amber_memory embed
```

**第 3 步：打开开关，先用影子模式**

```text
C:\CSstuff\Minicoda3\python.exe -m amber_memory enable
C:\CSstuff\Minicoda3\python.exe -m amber_memory auto-recall shadow
```

**第 4 步：开机自启，并且马上启动服务器**

```text
powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1 -StartNow
C:\CSstuff\Minicoda3\python.exe -m amber_memory server-status
```

等大约 30–40 秒（模型加载），`server-status` 显示 `memory ready` 就好了。

**第 5 步：接上 Claude Code**

```text
C:\CSstuff\Minicoda3\python.exe scripts\setup_claude_code.py
```

它会一步一步问你（每步都先给你看要改什么，改之前先备份）。最后 **重启 Claude Code**。

**第 6 步：正常用几天**，然后看看它“本来会”加什么记忆：

```text
C:\CSstuff\Minicoda3\python.exe -m amber_memory recall-log
```

**第 7 步：满意了就真的打开**

```text
C:\CSstuff\Minicoda3\python.exe -m amber_memory auto-recall on
```

想撤销安装：`setup_claude_code.py --remove` 和 `install_autostart.ps1 -Remove`。

---

## 5. 还没验证的

- 在 **你真正的 Claude Code** 里跑 hook：时间多长、那行小字显不显示。
- **测试 3（下毒测试）：** 用 Claude 本身，看它会不会听记忆里藏着的命令。等你装好以后，我可以用几条虚构的“毒记忆”在临时数据库里测一下（要你同意，因为会用你的 Claude 用量）。
- 你的真实记忆：数据库还是空的。

---

## 6. 下一步：M3

写记忆：`remember`（记住）工具、收件箱、秘密检查、会话结束后的复盘员。

# 月牙镇游艺社 · Agent 游戏起步包

压缩包只有一个新目录 `moonlit-arcade/`。把它放进现有 `agent_project`，不用替换根目录的 README、配置或代码。如果已有同名目录，先解压到别处做比较，不要覆盖。
三个游戏彼此不导入代码，一个游戏就是一个可独立带走的目录：

| 子目录（均位于 games/） | 标题 | 状态 |
|---|---|---|
| fox-steals-the-moon | 偷月亮的狐狸 | 十轮中文网页小游戏，可完整通关 |
| dragon-wont-listen | 我家龙凭什么不听我的 | 仅立项卡，无可执行游戏 |
| forbidden-moon | 全城禁止说“月亮” | 仅立项卡，无可执行游戏 |

## Windows 一分钟开局

从已有的 `agent_project` 目录打开 PowerShell：

```powershell
cd .\moonlit-arcade\games\fox-steals-the-moon
uv run --offline python app.py
```

在浏览器打开 **http://127.0.0.1:8781**。点地图选人（免费），点行动花一轮。Ctrl+C 关服。需要本机有 uv 可发现的 Python 3.10 或以上；零第三方运行依赖，不装 Docker、不联网下载模型、不需要 key。若 uv 找不到解释器，请先用 `uv python list --only-installed` 确认；已有 Python 也可直接 `py -3 app.py`。端口占用时：`uv run --offline python app.py --port 8782`。

内网模型、PM2、测试、开发结构与游戏规则见 [第一款游戏 README](games/fox-steals-the-moon/README.md)。

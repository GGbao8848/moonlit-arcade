# 月牙镇游艺社 · Agent 游戏起步包

压缩包只有一个新目录 `moonlit-arcade/`。把它放进现有 `agent_project`，不用替换根目录的 README、配置或代码。如果已有同名目录，先解压到别处做比较，不要覆盖。
三个游戏彼此不导入代码，一个游戏就是一个可独立带走的目录：

| 子目录（均位于 games/） | 标题 | 状态 |
|---|---|---|
| fox-steals-the-moon | 偷月亮的狐狸 | 十轮中文网页小游戏，可完整通关 |
| dragon-wont-listen | 我家龙凭什么不听我的 | 仅立项卡，无可执行游戏 |
| forbidden-moon | 全城禁止说“月亮” | 仅立项卡，无可执行游戏 |

## Windows 开玩

双击 [`games/fox-steals-the-moon/play.cmd`](games/fox-steals-the-moon/play.cmd)，浏览器会打开 **http://127.0.0.1:8781**。选择地图上的猫头鹰，故事就开始了。

需要已有 uv 和 Python 3.10 或以上，不安装额外依赖。同目录已有 `model.local.env` 时会读取它；没有就离线启动。若 8781 是别的程序，启动器会提醒，不会替你关闭进程或另开端口。

内网模型、PM2、测试、开发结构与游戏规则见 [第一款游戏 README](games/fox-steals-the-moon/README.md)。

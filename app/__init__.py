"""桌面控制台：给 official_bot.py 套一层窗口 + 托盘。

这里只放「外壳」相关的东西，qqbot/ 里的业务代码一行都不动：
    paths.py    目录与启动命令
    theme.py    深色配色 / 字体
    icon.py     程序图标（代码画，不带图片资源）
    store.py    配置读写（凭据、人设、开关）
    runner.py   子进程：启动 / 停止 / 重启、读日志、算状态
    tray.py     系统托盘
    ui/         窗口与各个页面
"""

__version__ = "1.0.0"

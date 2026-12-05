MiSans 字体说明
================

本目录下的 MiSans-Regular.ttf（常规）与 MiSans-Semibold.ttf（半粗）
是小米（Xiaomi）发布的 MiSans 字体，随 QQBot 控制台一起分发。

- 官方站点：https://hyperos.mi.com/font/zh/
- 授权：小米官方免费商用许可（个人与企业均可免费商用，可嵌入 App 分发）
- 限制：不得售卖或单独再许可字体文件本身，不得对字形做二次改编

控制台在启动时用 QFontDatabase.addApplicationFont 动态注册这些文件，
不写入系统字体目录，也不要求使用者提前安装。

如果不想随包带字体，删掉本目录的 .ttf 后程序会自动退回 Microsoft YaHei UI。

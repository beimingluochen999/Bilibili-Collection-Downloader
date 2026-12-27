# -*- coding: utf-8 -*-
"""B站收藏集下载器 —— 原生桌面窗口版启动入口（用于 PyInstaller 打包）。

本文件不复制业务逻辑，只导入主程序完成页面注册，再以 native 模式启动。
主程序 ImageExtractionUIadd.py 保持原样，便于命令行版与界面版共用同一份代码。

原生模式要点：
- NiceGUI 的原生窗口运行在 spawn 子进程中，因此入口必须能被重复导入，
  且需在最早期调用 multiprocessing.freeze_support()
- 打包后资源解压到 sys._MEIPASS，图标需按该路径解析
"""
from __future__ import annotations

import multiprocessing
import sys
from pathlib import Path


def resource_dir() -> Path:
    """返回资源所在目录：打包后为解压临时目录，开发态为脚本目录。"""
    if getattr(sys, 'frozen', False):
        return Path(getattr(sys, '_MEIPASS', Path(sys.executable).parent))
    return Path(__file__).resolve().parent


def main() -> None:
    # 导入主程序即完成 @ui.page('/') 等注册，不使用其命令行入口
    import ImageExtractionUIadd as core
    from nicegui import ui

    icon = resource_dir() / 'logo.ico'
    favicon = str(icon) if icon.is_file() else '🎴'

    ui.run(
        host='127.0.0.1',
        title=core.APP_TITLE,
        language='zh-CN',
        reload=False,
        show=False,
        native=True,
        window_size=(1100, 860),
        favicon=favicon,
        show_welcome_message=False,
        storage_secret='bilibili-collection-downloader-local',
    )


if __name__ in {'__main__', '__mp_main__'}:
    multiprocessing.freeze_support()
    main()

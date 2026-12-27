# -*- mode: python ; coding: utf-8 -*-
"""B站收藏集下载器 —— 原生桌面窗口版打包配置。

与浏览器版的差别：
- 入口改为 launcher_native.py（native=True，独立桌面窗口）
- 必须收集 pywebview 及其 Windows 后端（pythonnet / clr_loader / WebViews）
- 原生窗口走 spawn 子进程，需保留 multiprocessing 运行时钩子
"""
from PyInstaller.utils.hooks import collect_all

PROJECT = r'D:\git codelife\Bilibili-Collection-Downloader'
PYZBAR = r'C:\Users\beimi\AppData\Local\Programs\Python\Python314\Lib\site-packages\pyzbar'

datas = [
    (PROJECT + r'\logo.ico', '.'),
    (PROJECT + r'\logo.png', '.'),
    (PROJECT + r'\ImageExtractionUIadd.py', '.'),
    (PYZBAR + r'\libiconv.dll', 'pyzbar'),
    (PYZBAR + r'\libzbar-64.dll', 'pyzbar'),
    (PYZBAR + r'\zbar-LICENSE.txt', 'pyzbar'),
    (PROJECT + r'\LICENSE', '.'),
    (PROJECT + r'\README.md', '.'),
]
binaries = []
hiddenimports = [
    'ImageExtractionUIadd',
    'pyzbar',
    'pyzbar.pyzbar',
    'pyzbar.wrapper',
    'pyzbar.zbar_library',
    'PIL',
    'PIL.Image',
    'tkinter',
    'tkinter.filedialog',
    # 原生窗口后端
    'webview',
    'webview.platforms.edgechromium',
    'webview.platforms.winforms',
    'webview.platforms.mshtml',
    'clr_loader',
    'clr_loader.netfx',
    'pythonnet',
    'bottle',
    'proxy_tools',
    'cffi',
    '_cffi_backend',
]

for pkg in (
    'nicegui',
    'webview',
    'clr_loader',
    'pythonnet',
    'bottle',
    'proxy_tools',
    'cffi',
    'engineio',
    'socketio',
    'uvicorn',
    'fastapi',
    'starlette',
    'cv2',
    'numpy',
    'pyzbar',
    'PIL',
    'python_multipart',
    'multipart',
    'certifi',
    'charset_normalizer',
    'idna',
    'requests',
    'urllib3',
    'ifaddr',
    'itsdangerous',
    'docutils',
    'markdown2',
    'pygments',
    'vbuild',
    'watchfiles',
    'httptools',
    'websockets',
    'wsproto',
    'h11',
    'anyio',
    'sniffio',
    'orjson',
    'aiofiles',
    'aiohttp',
):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

a = Analysis(
    [PROJECT + r'\launcher_native.py'],
    pathex=[PROJECT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib',
        'scipy',
        'pandas',
        'PyQt5',
        'PyQt6',
        'PySide2',
        'PySide6',
        'IPython',
        'jupyter',
        'notebook',
        'pytest',
        'setuptools._distutils',
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Bilibili-Collection-Downloader',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=PROJECT + r'\logo.ico',
    version=None,
)

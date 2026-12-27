# B站收藏集下载器

一个用于下载哔哩哔哩「收藏集」卡牌图片与动态卡视频的桌面工具。支持二维码图片识别与直接粘贴分享链接两种输入方式，提供 **NiceGUI 网页图形界面** 与 **命令行** 两种使用形态。

- 当前版本：`1.0.0`（NiceGUI 图形界面版）
- 界面版维护者：北冥洛臣
- 核心业务逻辑原作者：**创生R（[@ChuangSR](https://github.com/ChuangSR)）**
- 上游项目：<https://github.com/ChuangSR/BilibiliCollectionExtraction>
- 开源协议：**GNU General Public License v3.0（GPL-3.0）**，详见 [LICENSE](LICENSE) 与下文「开源协议与署名」

> ⚠️ 本项目是基于上游 GPL-3.0 项目的**修改版本**，不是原项目的官方发布。原项目最新版为 `v1.4.0`（命令行版）。

---

## 目录

- [功能特性](#功能特性)
- [环境要求](#环境要求)
- [安装](#安装)
- [图形界面版](#图形界面版)
- [命令行版](#命令行版)
- [输出目录结构](#输出目录结构)
- [相比上游的改动](#相比上游的改动)
- [常见问题](#常见问题)
- [开源协议与署名](#开源协议与署名)
- [免责声明](#免责声明)

---

## 功能特性

### 输入方式
- 二维码图片识别：上传含收藏集二维码的图片，自动解码出链接
- 直接粘贴链接：支持完整分享链接、`b23.tv` 短链（自动跟随重定向解析）
- 分享文案直贴：可粘贴带标题、表情的整段 B站分享文案，自动提取其中的链接

### 下载能力
- 下载收藏集内全部卡牌图片，按图片真实格式保存扩展名（png / jpg / webp / gif / bmp）
- 下载动态卡视频（mp4），优先使用无水印源，按 URL 路径去重 CDN 镜像
- 下载范围可选：**活动下全部收藏集** 或 **仅链接指向的单个收藏集**
- 可只导出接口原始 JSON 数据而不下载任何图片

### 稳定性与体验（图形界面版）
- 全部网络请求带超时与指数退避重试；4xx 客户端错误不做无谓重试
- 流式下载 + `.part` 临时文件 + 原子改名，中断或取消不留半截文件
- 单个收藏集 / 单张卡失败自动隔离，不中断整批任务，结束后给出失败清单
- 断点续传式跳过：已下载且非空的文件自动跳过
- 任务可中途取消，实时进度条与分类计数（收藏集 / 卡牌 / 图片 / 视频 / 跳过 / 流量）
- 分级彩色日志，支持清空与导出为 txt
- 文件名安全处理：非法字符、控制字符、Windows 保留名（`CON`/`NUL` 等）、重名冲突
- 深色 / 浅色主题切换，保存目录记忆
- 可选完成后打包为 ZIP

---

## 环境要求

| 项目 | 要求 |
| --- | --- |
| 操作系统 | Windows（主要验证平台）；Linux / macOS 理论可用，未验证 |
| Python | 3.10 及以上（本项目在 **3.14.7** 上验证通过） |
| 浏览器 | 图形界面版需要现代浏览器（Edge / Chrome 等） |

本项目实测通过的依赖版本组合：

| 依赖 | 实测版本 |
| --- | --- |
| nicegui | 4.2.0 |
| opencv-python | 5.1.0 |
| pyzbar | 0.1.9 |
| requests | 2.34.2 |
| numpy | 2.5.5 |

> `pyzbar` 在 Windows 下依赖 `libiconv.dll` 与 `libzbar-64.dll`。通过 pip 安装的 `pyzbar` 通常已自带；若报缺少 DLL，请安装 [Visual C++ Redistributable](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist) 或手动补齐这两个 DLL。

---

## 安装

```bash
pip install -r requirements.txt
```

> **注意**：`requirements.txt` 中部分版本号是上游项目留下的旧固定版本（如 `opencv-python==4.10.0.84`、`numpy==2.1.1`），在较新的 Python（3.13 / 3.14）上可能没有对应 wheel。若安装失败，可改为不锁版本安装：
>
> ```bash
> pip install nicegui opencv-python pyzbar requests numpy
> ```

如需以独立桌面窗口（而非浏览器标签页）运行图形界面，额外安装：

```bash
pip install pywebview
```

---

## 图形界面版

### 启动

```bash
python ImageExtractionUIadd.py
```

启动后会自动打开浏览器，默认地址 `http://127.0.0.1:8770`。

> **多 Python 环境提示**：若机器上存在多个 Python，请确认用的是**装有依赖的那个解释器**。例如本机依赖装在系统 Python 中，需显式指定：
>
> ```bash
> "C:\Users\<用户名>\AppData\Local\Programs\Python\Python314\python.exe" ImageExtractionUIadd.py
> ```
>
> 否则会报 `ModuleNotFoundError: No module named 'nicegui'`。

### 启动参数

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--port` | `8770` | 本地服务端口 |
| `--host` | `127.0.0.1` | 监听地址，默认仅本机可访问 |
| `--native` | 关闭 | 以独立桌面窗口打开（需 `pywebview`），窗口尺寸 1100×860 |
| `--no-browser` | 关闭 | 启动后不自动打开浏览器 |

示例：

```bash
# 换端口启动
python ImageExtractionUIadd.py --port 9000

# 独立桌面窗口
python ImageExtractionUIadd.py --native

# 只起服务，自己手动开浏览器
python ImageExtractionUIadd.py --no-browser
```

> 默认只监听 `127.0.0.1`，不对外网暴露。若改 `--host 0.0.0.0`，同局域网内其他设备也能访问该界面，请自行评估风险。

### 界面操作流程

界面按三步卡片式布局：

**1. 输入收藏集来源**
- 「粘贴链接」标签页：粘贴链接或整段分享文案
- 「二维码图片」标签页：选择或拖入图片（≤12 MB，支持 png / jpg / jpeg / bmp / webp），上传后即时预览并显示识别出的链接

**2. 下载选项**

| 选项 | 默认 | 说明 |
| --- | --- | --- |
| 保存目录 | `下载/bilibili_collections` | 不存在会自动创建；可用「选目录」调起系统对话框，「打开目录」直达资源管理器 |
| 下载范围 | 活动下全部收藏集 | 另可选「仅链接指向的收藏集」（需链接含 `lottery_id`） |
| 失败重试次数 | 3 | 可调 1–8，网络差时调大 |
| 超时（秒） | 20 | 可调 5–120 |
| 仅导出数据为 JSON | 关 | 勾选后自动禁用视频下载 |
| 下载动态卡视频 | 开 | mp4，文件较大 |
| 跳过已下载文件 | 开 | 重复运行不重复下载 |
| 保存接口原始 JSON | 开 | 保存 `act_basic.json` / `lottery_detail.json` |
| 完成后打包为 ZIP | 关 | 打包到保存目录的同级位置 |

**3. 开始下载**
- 「开始下载」启动任务，运行中可点「取消任务」安全停止
- 实时显示阶段、进度条与分类计数
- 失败项以折叠列表展示，日志可清空 / 导出
- 任务结束后可一键「打开结果目录」

---

## 命令行版

`ImageExtraction.py` 为上游原版命令行脚本（版本 `1.4.0`），功能与参数保持上游行为。

| 参数 | 说明 |
| --- | --- |
| `-f` | 含收藏集二维码的图片路径（与 `-u` 二选一，必填其一） |
| `-u` | 收藏集 URL，支持完整分享链接与 `b23.tv` 短链（与 `-f` 二选一，建议用引号包裹） |
| `-p` | 输出路径，默认 `./img` |
| `--only-data` | 只导出接口 JSON，不下载图片 |
| `-v` / `--video` | 下载动态卡视频，默认开启；用 `--no-video` 关闭 |

示例：

```bash
# 二维码图片输入
python ImageExtraction.py -f qrcode.jpg -p ./out

# 完整分享链接
python ImageExtraction.py -u "https://www.bilibili.com/h5/mall/digital-card/home?...&act_id=282&lottery_id=347"

# b23.tv 短链，且不下视频
python ImageExtraction.py -u "https://b23.tv/xxxxxx" --no-video

# 只导数据
python ImageExtraction.py -f qrcode.jpg --only-data
```

目录中的 `ImageExtraction.exe` 是上游发布的打包版可执行文件，参数同上。

> **行为差异**：命令行版沿用上游逻辑——链接含 `lottery_id` 时只下对应收藏集；图形界面版默认下载活动下**全部**收藏集，可通过「下载范围」切换为单个。

---

## 输出目录结构

```
保存目录/
├── act_basic.json              # 活动基础信息（含 lottery_list 等全部字段）
├── 收藏集名称1/
│   ├── lottery_detail.json     # 该收藏集详情的完整原始数据
│   ├── 卡牌名称1.png           # 扩展名按图片真实格式判定
│   ├── 卡牌名称2.jpg
│   ├── 卡牌名称2.mp4           # 动态卡视频
│   └── 卡牌名称2_2.mp4         # 同一张卡有多个视频源时加序号
└── 收藏集名称2/
    └── ...
```

- 勾选「完成后打包为 ZIP」时，会在保存目录的**同级**生成 `保存目录名.zip`
- 下载过程中的临时文件后缀为 `.part`，正常结束或取消后不会残留
- 同名卡牌自动加序号（如 `普通卡A_2.png`），避免互相覆盖

---

## 相比上游的改动

本项目在上游 `1.4.0` 核心业务逻辑（接口调用、参数解析、视频源选取）基础上，重构了界面并加固了下载流程。

### 界面层
- 由 tkinter 全面重构为 **NiceGUI** 网页界面，卡片式三步布局
- 二维码改为浏览器内拖拽上传 + 即时预览，替代本地文件对话框
- 新增实时进度条、分类计数、分级彩色日志、失败清单、日志导出、深色模式、结果目录直达
- 工作线程与界面通信改为队列 + 定时器刷新，避免跨线程直接操作控件

### 修复的缺陷
| 问题 | 修复方式 |
| --- | --- |
| 网络请求无超时，可能永久卡死 | 全部请求加连接/读取超时 + 指数退避重试，4xx 不重试 |
| 图片一律存成 `.png` | 按文件头判定真实格式（png/jpg/webp/gif/bmp） |
| `cv2.imread` 读中文路径失败崩溃 | 改为内存解码，不依赖文件路径 |
| 多个二维码内容被拼成一个字符串 | 改为择优选取带 `act_id` 的链接 |
| 下载中断留下半截文件 | `.part` 临时文件 + 长度校验 + 原子改名，失败自动清理 |
| 单个收藏集/单卡失败中断整批 | 失败隔离 + 末尾汇总清单 |
| 同名卡牌互相覆盖 | 自动加序号 |
| Windows 保留名（`CON`/`NUL` 等）建目录失败 | 统一加前缀规避，并处理控制字符、首尾点与空格、长度上限 |
| 接口返回非 JSON（风控/需登录）报错含义不清 | 给出可读提示 |
| 保存目录只判断存在性 | 改为真实写探针，提前暴露权限问题 |
| 二维码识别成功率低 | 增加放大、自适应二值化、Otsu、锐化等多策略兜底 |

### 新增能力
- 下载范围可选（全部 / 仅当前收藏集）
- 跳过已下载文件、失败重试次数、超时时长均可配置
- 任务中途取消
- 完成后打包 ZIP
- 从整段分享文案中自动提取链接
- 保存目录记忆

### 验证情况
以本地模拟接口进行了 28 项端到端自测，全部通过，覆盖：正常下载、503 重试、断点跳过、仅数据模式、单个/全部范围、短链重定向、中途取消无残留、ZIP 打包、非法输入、真实二维码解码。另经浏览器实际打开界面确认控件渲染与交互正常。

> 上述测试基于本地模拟接口，**未针对 B站线上接口做大规模实测**。线上接口的字段与风控策略可能变化。

---

## 常见问题

**启动报 `ModuleNotFoundError: No module named 'nicegui'`**
机器上有多个 Python，当前用的解释器没装依赖。用 `python -c "import sys; print(sys.executable)"` 确认解释器路径，改用装有依赖的那个，或在当前解释器下重新 `pip install -r requirements.txt`。

**二维码识别不出来**
换更清晰、二维码占比更大的图片；或直接在「粘贴链接」中贴分享链接。若提示依赖不可用，检查 `opencv-python` 与 `pyzbar` 是否装好、Windows 下 DLL 是否齐全。

**下载很慢**
与 B站服务器限速有关，没有报错即为正常运行。视频文件较大，可取消勾选视频只下图片。

**提示接口返回错误 / 不是合法 JSON**
可能是活动已结束、链接失效，或触发了风控。换用完整分享链接重试，或稍后再试。

**「仅链接指向的收藏集」报错说缺 `lottery_id`**
该模式要求链接中带 `lottery_id`。`b23.tv` 短链解析后若不含该参数，请改用「活动下全部收藏集」。

**端口被占用**
用 `--port` 换一个端口启动。

**想关掉自动打开浏览器**
加 `--no-browser`，然后自行访问 `http://127.0.0.1:8770`。

---

## 开源协议与署名

### 协议

本项目采用 **GNU General Public License v3.0** 授权，完整协议文本见仓库根目录 [LICENSE](LICENSE)。

```
B站收藏集下载器（NiceGUI 图形界面版）
Copyright (C) 2026 北冥洛臣（界面重构与下载流程加固部分）
Copyright (C) 创生R (@ChuangSR)（核心业务逻辑，来自上游项目）

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
```

### 上游归属

本项目的核心业务逻辑（B站接口调用、`act_id` / `lottery_id` 参数解析、卡牌图片与视频地址提取等）来自：

- 项目：**BilibiliCollectionExtraction**
- 作者：**创生R（[@ChuangSR](https://github.com/ChuangSR)）**
- 地址：<https://github.com/ChuangSR/BilibiliCollectionExtraction>
- 协议：**GPL-3.0**（上游仓库根目录含标准 GPL-3.0 `LICENSE` 全文）
- 参考版本：`v1.4.0`

`ImageExtraction.py` 与 `ImageExtraction.exe` 基本保持上游原样；`ImageExtractionUIadd.py` 为在其基础上的修改版本。感谢原作者的开源工作。

### 修改声明（GPL-3.0 第 5 条 a 项）

本仓库是上游项目的**修改版本**，主要修改内容与日期：

| 日期 | 修改内容 | 修改者 |
| --- | --- | --- |
| 2026-12-27 | 界面由 tkinter 重构为 NiceGUI；重写下载流程（超时重试、原子落盘、失败隔离、取消、进度与日志）；修复图片扩展名、中文路径二维码解码、文件名与重名冲突等缺陷；新增下载范围、跳过已下载、ZIP 打包等选项 | 北冥洛臣 |

### 再分发要求

若你要分发本项目或其衍生版本，按 GPL-3.0 需满足（要点，非法律意见）：

1. **保持 GPL-3.0**：整个作品必须以 GPL-3.0 授权，不得改为闭源或更严格的协议（第 5 条 c 项）
2. **提供完整源码**：分发可执行文件时，必须同时提供或按第 6 条方式提供对应的完整源码
3. **保留署名与协议声明**：保留原作者版权信息、本修改声明、协议文本与免责声明（第 4、5 条）
4. **标注修改**：显著说明你做了修改及修改日期（第 5 条 a 项）
5. **不得附加额外限制**：不得对下游接收者行使本协议授予的权利施加额外限制（第 10 条）

### 第三方依赖

本项目依赖的第三方库各自适用其自身协议，不属于本项目的 GPL 授权范围，分发时请一并遵守：

| 依赖 | 协议 |
| --- | --- |
| [NiceGUI](https://github.com/zauberzeug/nicegui) | MIT |
| [OpenCV (opencv-python)](https://github.com/opencv/opencv) | Apache-2.0（OpenCV 4.5.0 起） |
| [pyzbar](https://github.com/NaturalHistoryMuseum/pyzbar) | MIT（其绑定的 zbar 库为 LGPL-2.1） |
| [Requests](https://github.com/psf/requests) | Apache-2.0 |
| [NumPy](https://github.com/numpy/numpy) | BSD-3-Clause |
| [pywebview](https://github.com/r0x0r/pywebview)（可选） | BSD-3-Clause |

> 上表为便于合规查阅的整理，具体以各依赖仓库当次所用版本的 LICENSE 为准。

---

## 免责声明

- 本程序按「现状」提供，**不提供任何明示或默示担保**，详见 GPL-3.0 第 15、16 条。
- 本工具仅用于个人学习与备份自己已合法获得的收藏集内容。请遵守哔哩哔哩用户协议及相关法律法规，尊重内容创作者与版权方权益。
- 请勿用于批量抓取、商业转售、二次分发他人作品等侵权用途。因使用本工具产生的任何后果由使用者自行承担。
- 本项目与哔哩哔哩官方无关联，未获其认可或支持。接口为站点公开接口的调用，可能随站点调整而失效。

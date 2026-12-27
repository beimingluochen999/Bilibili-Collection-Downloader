# B站收藏集下载器（桌面版）

一个用于下载哔哩哔哩「收藏集」卡牌图片与动态卡视频的 Windows 桌面工具。双击即用，无需安装 Python 或任何依赖。本程序使用千问AI生成。非专业开发者，未经专业测试。

- 当前版本：`1.0.0`
- 维护者：北冥洛臣
- 核心业务逻辑原作者：**创生R（[@ChuangSR](https://github.com/ChuangSR)）**
- 上游项目：<https://github.com/ChuangSR/BilibiliCollectionExtraction>
- 开源协议：**GNU General Public License v3.0（GPL-3.0）**，全文见 [LICENSE](LICENSE)

> ⚠️ 本程序是基于上游 GPL-3.0 项目的**修改版本**，不是原项目的官方发布。

---

## 使用教程

### 1. 启动

双击 **`B站收藏集下载器-桌面版.exe`**，会弹出一个独立桌面窗口（1100×860），不需要浏览器。

- **首次启动需要等待十几秒**：单文件程序要先在后台解压资源，窗口出现前请勿反复双击。
- 系统要求：Windows 10 / 11（64 位）。窗口基于系统自带的 WebView2 运行时，Win11 已内置；若窗口无法显示，请安装 [Microsoft Edge WebView2 运行时](https://developer.microsoft.com/microsoft-edge/webview2/)。
- 程序只在本机运行（监听 `127.0.0.1`），不对局域网或外网开放。
- 关闭窗口即退出程序；若正在下载，请先点「取消任务」再关闭。

### 2. 输入收藏集来源

窗口第一步提供两种输入方式，任选其一：

| 方式 | 操作 |
| --- | --- |
| **粘贴链接** | 把收藏集分享链接贴进输入框。支持完整分享链接、`b23.tv` 短链，也可以直接粘贴带标题表情的**整段分享文案**，程序会自动提取其中的链接 |
| **二维码图片** | 选择或拖入含收藏集二维码的图片（≤12 MB，支持 png / jpg / jpeg / bmp / webp），上传后即时预览并自动识别出链接 |

> 获取入口：B站 App 内打开收藏集活动页 → 分享 → 复制链接或保存分享图。

### 3. 设置下载选项

| 选项 | 默认 | 说明 |
| --- | --- | --- |
| 保存目录 | `下载/bilibili_collections` | 不存在会自动创建；「选目录」调起系统对话框，「打开目录」直达资源管理器；目录会被记住，下次启动自动填入 |
| 下载范围 | 活动下全部收藏集 | 另可选「仅链接指向的收藏集」（要求链接含 `lottery_id`） |
| 失败重试次数 | 3 | 可调 1–8，网络差时调大 |
| 超时（秒） | 20 | 可调 5–120 |
| 仅导出数据为 JSON | 关 | 只保存接口数据、不下图片；勾选后自动禁用视频下载 |
| 下载动态卡视频 | 开 | mp4，文件较大，不需要可取消勾选 |
| 跳过已下载文件 | 开 | 重复运行不重复下载，中断后再跑等于续传 |
| 保存接口原始 JSON | 开 | 保存 `act_basic.json` / `lottery_detail.json` |
| 完成后打包为 ZIP | 关 | 在保存目录的同级位置生成压缩包 |

### 4. 开始下载

1. 点 **「开始下载」**，实时显示阶段、进度条与分类计数（收藏集 / 卡牌 / 图片 / 视频 / 跳过 / 流量）。
2. 运行中可随时点 **「取消任务」** 安全停止，不会留下半截文件。
3. 单个收藏集或单张卡失败不会中断整批任务，结束后在失败清单中汇总。
4. 任务完成后点「打开目录」查看结果；运行日志可清空或导出为 txt。
5. 右上角按钮可切换深色 / 浅色主题。

### 5. 下载结果

```
保存目录/
├── act_basic.json              # 活动基础信息
├── 收藏集名称1/
│   ├── lottery_detail.json     # 该收藏集的完整原始数据
│   ├── 卡牌名称1.png           # 扩展名按图片真实格式保存（png/jpg/webp/gif/bmp）
│   ├── 卡牌名称2.jpg
│   └── 卡牌名称2.mp4           # 动态卡视频
└── 收藏集名称2/
    └── ...
```

- 同名卡牌自动加序号（如 `普通卡A_2.png`），不会互相覆盖。
- 下载中的临时文件后缀为 `.part`，正常结束或取消后不会残留。

### 常见问题

**双击后没反应 / 窗口迟迟不出现**
首次启动在解压资源，等十几秒；若始终无窗口，检查是否缺少 WebView2 运行时，或被杀毒软件拦截（本程序未做代码签名，可能触发 SmartScreen 提示，选择「仍要运行」）。

**二维码识别不出来**
换更清晰、二维码占比更大的图片，或改用「粘贴链接」直接贴分享链接。

**下载很慢**
与 B站服务器限速有关，没有报错即为正常。视频较大，可取消勾选视频只下图片。

**提示接口返回错误 / 不是合法 JSON**
可能是活动已结束、链接失效或触发风控。换用完整分享链接重试，或稍后再试。

**「仅链接指向的收藏集」提示缺 `lottery_id`**
该模式要求链接中带 `lottery_id`；短链解析后若不含该参数，请改用「活动下全部收藏集」。

---

## 开源协议与署名

### 协议

本程序采用 **GNU General Public License v3.0** 授权，完整协议文本见 [LICENSE](LICENSE)。

```
B站收藏集下载器（桌面版）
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

本程序的核心业务逻辑（B站接口调用、`act_id` / `lottery_id` 参数解析、卡牌图片与视频地址提取等）来自：

- 项目：**BilibiliCollectionExtraction**
- 作者：**创生R（[@ChuangSR](https://github.com/ChuangSR)）**
- 地址：<https://github.com/ChuangSR/BilibiliCollectionExtraction>
- 协议：**GPL-3.0**
- 参考版本：`v1.4.0`

感谢原作者的开源工作。

### 修改声明（GPL-3.0 第 5 条 a 项）

本程序是上游项目的**修改版本**，主要修改内容与日期：

| 日期 | 修改内容 | 修改者 |
| --- | --- | --- |
| 2026-12-27 | 界面由 tkinter 重构为 NiceGUI 并封装为原生桌面窗口程序；重写下载流程（超时重试、原子落盘、失败隔离、取消、进度与日志）；修复图片扩展名、中文路径二维码解码、文件名与重名冲突等缺陷；新增下载范围、跳过已下载、ZIP 打包等选项 | 北冥洛臣 |

### 源码获取

按 GPL-3.0 第 6 条，分发本可执行文件时必须同时提供对应的完整源码。本程序的完整源码（含主程序 `ImageExtractionUIadd.py`、启动器 `launcher_native.py`、打包配置 `native.spec`）与本 README、LICENSE 位于同一发布包内；单独转发 exe 时请一并附上源码，或提供等效的源码获取方式。

### 再分发要求

若你要分发本程序或其衍生版本，按 GPL-3.0 需满足（要点，非法律意见）：

1. **保持 GPL-3.0**：整个作品必须以 GPL-3.0 授权，不得改为闭源或更严格的协议（第 5 条 c 项）
2. **提供完整源码**：分发可执行文件时，必须同时提供或按第 6 条方式提供对应的完整源码
3. **保留署名与协议声明**：保留原作者版权信息、本修改声明、协议文本与免责声明（第 4、5 条）
4. **标注修改**：显著说明你做了修改及修改日期（第 5 条 a 项）
5. **不得附加额外限制**：不得对下游接收者行使本协议授予的权利施加额外限制（第 10 条）

### 第三方依赖

本程序内置的第三方库各自适用其自身协议，不属于本项目的 GPL 授权范围，分发时请一并遵守：

| 依赖 | 协议 |
| --- | --- |
| [NiceGUI](https://github.com/zauberzeug/nicegui) | MIT |
| [pywebview](https://github.com/r0x0r/pywebview) | BSD-3-Clause |
| [OpenCV (opencv-python)](https://github.com/opencv/opencv) | Apache-2.0（OpenCV 4.5.0 起） |
| [pyzbar](https://github.com/NaturalHistoryMuseum/pyzbar) | MIT（其绑定的 zbar 库为 LGPL-2.1，随包附带 `zbar-LICENSE.txt`） |
| [Requests](https://github.com/psf/requests) | Apache-2.0 |
| [NumPy](https://github.com/numpy/numpy) | BSD-3-Clause |

> 上表为便于合规查阅的整理，具体以各依赖仓库当次所用版本的 LICENSE 为准。

---

## 免责声明

- 本程序按「现状」提供，**不提供任何明示或默示担保**，详见 GPL-3.0 第 15、16 条。
- 本工具仅用于个人学习与备份自己已合法获得的收藏集内容。请遵守哔哩哔哩用户协议及相关法律法规，尊重内容创作者与版权方权益。
- 请勿用于批量抓取、商业转售、二次分发他人作品等侵权用途。因使用本工具产生的任何后果由使用者自行承担。
- 本项目与哔哩哔哩官方无关联，未获其认可或支持。接口为站点公开接口的调用，可能随站点调整而失效。

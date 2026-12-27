#本项目实现逻辑来自创生R，原项目地址https://github.com/ChuangSR/BilibiliCollectionExtraction
#图形化实现：北冥洛臣，使用千问AI进行了重构
from __future__ import annotations

import argparse
import base64
import json
import logging
import os
import queue
import re
import threading
import time
import traceback
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import parse_qs, urlparse

import requests
from requests.adapters import HTTPAdapter
try:
    import cv2
    import numpy as np
    from pyzbar.pyzbar import decode as zbar_decode
    QR_READY = True
    QR_IMPORT_ERROR = ''
except Exception as exc:  # 依赖缺失时给出可读提示，而不是直接崩溃
    cv2 = None
    np = None
    zbar_decode = None
    QR_READY = False
    QR_IMPORT_ERROR = str(exc)

from nicegui import app, run, ui

AUTHOR = '北冥洛臣'
VERSION = '1.0.0'
GITHUB_URL = 'https://github.com/beimingluochen999/Bilibili-Collection-Downloader'
APP_TITLE = 'B站收藏集下载器'

DEFAULT_SUBDIR = 'bilibili_collections'
MAX_LOG_LINES = 3000

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36 Edg/129.0.0.0')

BROWSER_HEADERS = {
    'accept': ('text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,'
               'image/webp,image/apng,*/*;q=0.8'),
    'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8',
    'cache-control': 'no-cache',
    'pragma': 'no-cache',
    'user-agent': UA,
}

API_HEADERS = {
    'accept': 'application/json, text/plain, */*',
    'accept-language': 'zh-CN,zh;q=0.9',
    'cache-control': 'no-cache',
    'origin': 'https://www.bilibili.com',
    'referer': 'https://www.bilibili.com/',
    'user-agent': UA,
}

ASSET_HEADERS = {
    'accept': '*/*',
    'accept-language': 'zh-CN,zh;q=0.9',
    'referer': 'https://www.bilibili.com/',
    'user-agent': UA,
}

API_ACT_BASIC = 'https://api.bilibili.com/x/vas/dlc_act/act/basic'
API_LOTTERY_DETAIL = 'https://api.bilibili.com/x/vas/dlc_act/lottery_home_detail'

# Windows 保留设备名，不能作为文件/目录名
_RESERVED_NAMES = {
    'CON', 'PRN', 'AUX', 'NUL',
    *(f'COM{i}' for i in range(1, 10)),
    *(f'LPT{i}' for i in range(1, 10)),
}
_ILLEGAL_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')
_URL_IN_TEXT = re.compile(r'https?://[^\s\u4e00-\u9fff"\'<>）】]+')


class TaskCancelled(Exception):
    """用户主动取消任务。"""


# ===================== 通用工具 =====================

def sanitize_filename(name: object, fallback: str = 'untitled', max_len: int = 100) -> str:
    """清理文件名：非法字符、控制字符、保留名、首尾空白与点、长度上限。"""
    text = _ILLEGAL_CHARS.sub('_', str(name or '')).strip()
    text = text.strip(' .')
    if len(text) > max_len:
        text = text[:max_len].rstrip(' .')
    if not text:
        text = fallback
    if text.split('.')[0].upper() in _RESERVED_NAMES:
        text = f'_{text}'
    return text


def unique_path(path: Path) -> Path:
    """目录重名时追加序号，避免不同收藏集互相覆盖。"""
    if not path.exists():
        return path
    for i in range(2, 1000):
        candidate = path.with_name(f'{path.name}_{i}')
        if not candidate.exists():
            return candidate
    return path.with_name(f'{path.name}_{int(time.time())}')


def guess_image_suffix(payload: bytes, url: str) -> str:
    """按文件头判定真实图片格式，避免把 jpg/webp 硬存成 .png。"""
    if payload.startswith(b'\x89PNG\r\n\x1a\n'):
        return '.png'
    if payload.startswith(b'\xff\xd8\xff'):
        return '.jpg'
    if payload.startswith(b'GIF8'):
        return '.gif'
    if payload[:4] == b'RIFF' and payload[8:12] == b'WEBP':
        return '.webp'
    if payload[:2] == b'BM':
        return '.bmp'
    suffix = Path(urlparse(url).path).suffix.lower()
    return suffix if suffix in {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp'} else '.png'


def extract_urls(text: str) -> list[str]:
    """从分享文案中提取候选链接（B站分享文案常带标题、表情和中文）。"""
    urls = [u.rstrip('.,;，。；、') for u in _URL_IN_TEXT.findall(text or '')]
    seen: set[str] = set()
    result = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            result.append(url)
    return result


def extract_params(url: str) -> tuple[str | None, str | None]:
    """从 URL 查询参数中提取 act_id 与 lottery_id。"""
    try:
        params = parse_qs(urlparse(url).query)
    except Exception:
        return None, None
    return params.get('act_id', [None])[0], params.get('lottery_id', [None])[0]


def human_size(num: float) -> str:
    value = float(num)
    for unit in ('B', 'KB', 'MB', 'GB'):
        if abs(value) < 1024 or unit == 'GB':
            return f'{int(value)} B' if unit == 'B' else f'{value:.1f} {unit}'
        value /= 1024
    return f'{value:.1f} GB'


def is_writable_dir(path: Path) -> bool:
    """真实写探针，避免只判断 exists 导致后续写入才报错。"""
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / f'.write_test_{os.getpid()}_{int(time.time() * 1000)}'
        probe.write_bytes(b'ok')
        probe.unlink()
        return True
    except Exception:
        return False


def open_in_explorer(path: Path) -> None:
    """在系统文件管理器中打开目录（跨平台兜底）。"""
    if hasattr(os, 'startfile'):
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif os.name == 'posix':
        import subprocess
        opener = 'open' if sys_platform() == 'darwin' else 'xdg-open'
        subprocess.Popen([opener, str(path)])
    else:
        raise RuntimeError('当前系统不支持自动打开目录')


def sys_platform() -> str:
    import sys
    return sys.platform


# ===================== 二维码识别 =====================

def decode_qr_from_bytes(payload: bytes) -> list[str]:
    """内存解码二维码，多策略兜底；不写临时文件，中文路径同样可用。"""
    if not QR_READY:
        raise RuntimeError(f'二维码识别依赖不可用：{QR_IMPORT_ERROR}')
    if not payload:
        raise RuntimeError('图片内容为空，请重新选择图片。')

    array = np.frombuffer(payload, dtype=np.uint8)
    img = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if img is None:
        raise RuntimeError('无法解析该图片，请改用 PNG / JPG 格式。')

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    variants: Iterable[tuple[str, object]] = (
        ('原图', img),
        ('灰度', gray),
        ('放大', cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)),
        ('自适应二值化', cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 31, 10)),
        ('Otsu 二值化', cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]),
        ('锐化', cv2.filter2D(gray, -1, np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]]))),
    )
    for label, candidate in variants:
        try:
            decoded = zbar_decode(candidate)
        except Exception:
            continue
        texts = []
        for item in decoded or []:
            try:
                texts.append(item.data.decode('utf-8', errors='replace').strip())
            except Exception:
                continue
        texts = [t for t in texts if t]
        if texts:
            logging.info('二维码识别成功（策略：%s）', label)
            return texts
    return []


def pick_url_from_qr(texts: list[str]) -> str:
    """优先选取带 act_id 的链接，其次任意 http 链接。"""
    for text in texts:
        for url in extract_urls(text):
            if extract_params(url)[0]:
                return url
    for text in texts:
        urls = extract_urls(text)
        if urls:
            return urls[0]
    raise RuntimeError('二维码中没有识别到链接，请更换图片或直接粘贴分享链接。')


# ===================== 下载核心 =====================

@dataclass
class Options:
    url: str
    out_dir: Path
    scope: str = 'all'              # all | single
    only_data: bool = False
    download_video: bool = True
    skip_existing: bool = True
    retries: int = 3
    timeout: int = 20
    save_raw: bool = True
    make_zip: bool = False


@dataclass
class Stats:
    collections: int = 0
    cards: int = 0
    images: int = 0
    videos: int = 0
    skipped: int = 0
    bytes: int = 0
    failures: list[str] = field(default_factory=list)
    total_units: int = 0
    done_units: int = 0

    def summary(self) -> str:
        return (f'收藏集 {self.collections} 个｜卡牌 {self.cards} 张｜'
                f'图片 {self.images} 个｜视频 {self.videos} 个｜'
                f'跳过 {self.skipped} 个｜共 {human_size(self.bytes)}')


class Downloader:
    """收藏集抓取与下载。所有阻塞操作都在工作线程中执行，通过队列向界面汇报。"""

    def __init__(self, options: Options,
                 log: Callable[[str, str], None],
                 progress: Callable[['Stats', str], None],
                 cancel_event: threading.Event):
        self.opt = options
        self.log = log
        self.progress = progress
        self.cancel_event = cancel_event
        self.stats = Stats()
        self.session = requests.Session()
        adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16, max_retries=0)
        self.session.mount('https://', adapter)
        self.session.mount('http://', adapter)
        self._stage = '准备中'
        self._lock = threading.Lock()
        self._last_emit = 0.0
        self._details_cache: dict[str, dict] = {}

    # ---------- 基础请求 ----------

    def _check_cancel(self) -> None:
        if self.cancel_event.is_set():
            raise TaskCancelled()

    def _emit(self, stage: str | None = None, force: bool = False) -> None:
        if stage:
            self._stage = stage
        now = time.monotonic()
        if force or now - self._last_emit >= 0.15:
            self._last_emit = now
            try:
                self.progress(self.stats, self._stage)
            except Exception:
                pass

    def _request(self, url: str, *, headers: dict, params: dict | None = None,
                 stream: bool = False, allow_redirects: bool = True,
                 desc: str = '请求') -> requests.Response:
        """带重试的统一请求入口；4xx（除 429）不重试，网络/5xx 指数退避重试。"""
        attempts = max(1, self.opt.retries)
        last_error: Exception | None = None
        for attempt in range(1, attempts + 1):
            self._check_cancel()
            try:
                response = self.session.get(
                    url, headers=headers, params=params, stream=stream,
                    allow_redirects=allow_redirects,
                    timeout=(min(10, self.opt.timeout), self.opt.timeout),
                )
                if response.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(f'HTTP {response.status_code}', response=response)
                response.raise_for_status()
                return response
            except TaskCancelled:
                raise
            except Exception as exc:
                last_error = exc
                status = getattr(getattr(exc, 'response', None), 'status_code', None)
                if status is not None and 400 <= status < 500 and status != 429:
                    break  # 客户端错误重试无意义
                if attempt < attempts:
                    delay = min(8.0, 0.8 * (2 ** (attempt - 1)))
                    self.log(f'{desc}失败（第 {attempt}/{attempts} 次）：{exc}；{delay:.1f}s 后重试', 'warn')
                    deadline = time.monotonic() + delay
                    while time.monotonic() < deadline:
                        self._check_cancel()
                        time.sleep(0.1)
        raise RuntimeError(f'{desc}失败：{last_error}')

    def _get_json(self, url: str, params: dict, desc: str) -> dict:
        response = self._request(url, headers=API_HEADERS, params=params, desc=desc)
        try:
            data = response.json()
        except ValueError as exc:
            raise RuntimeError(f'{desc}返回内容不是合法 JSON（可能触发风控或需要登录）') from exc
        if data.get('code') != 0:
            raise RuntimeError(f'{desc}接口返回错误：code={data.get("code")} message={data.get("message")}')
        if not isinstance(data.get('data'), dict):
            raise RuntimeError(f'{desc}接口未返回有效 data 字段')
        return data

    # ---------- 链接解析 ----------

    def resolve_act_info(self, raw: str) -> tuple[str, str | None]:
        candidates = extract_urls(raw)
        if not candidates:
            cleaned = (raw or '').strip().strip('"').strip("'")
            if cleaned.startswith('b23.tv'):
                candidates = ['https://' + cleaned]
            else:
                raise RuntimeError('没有从输入中识别到链接，请粘贴完整分享链接或 b23.tv 短链。')

        for url in candidates:
            act_id, lottery_id = extract_params(url)
            if act_id:
                return act_id, lottery_id

        url = candidates[0]
        self.log('链接中没有 act_id，尝试跟随重定向解析…')
        response = self._request(url, headers=BROWSER_HEADERS, desc='解析短链')
        for resp in list(response.history) + [response]:
            act_id, lottery_id = extract_params(resp.url)
            if act_id:
                return act_id, lottery_id
        raise RuntimeError(f'无法从链接中解析 act_id，请确认这是收藏集链接：{url}')

    # ---------- 数据抓取 ----------

    def fetch_act(self, act_id: str) -> dict:
        data = self._get_json(API_ACT_BASIC, {'act_id': act_id}, 'act/basic')
        if not (data['data'].get('lottery_list') or []):
            raise RuntimeError('该活动下没有任何收藏集，可能链接已失效或活动已结束。')
        return data

    def fetch_detail(self, act_id: str, lottery_id: str) -> dict:
        """预读阶段已取过的详情直接复用缓存，避免同一收藏集请求两次。"""
        if lottery_id in self._details_cache:
            return self._details_cache[lottery_id]
        detail = self._get_json(API_LOTTERY_DETAIL,
                                {'act_id': act_id, 'lottery_id': lottery_id},
                                'lottery_home_detail')
        self._details_cache[lottery_id] = detail
        return detail

    # ---------- 落盘 ----------

    def _save_json(self, data: dict, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + '.tmp')
        with tmp.open('w', encoding='utf-8') as fp:
            json.dump(data, fp, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        self.log(f'原始数据已保存：{path.name}')

    def _download_to(self, url: str, target: Path, *, desc: str) -> int:
        """流式下载到 .part 再原子改名；取消/失败时清理临时文件。"""
        if self.opt.skip_existing and target.exists() and target.stat().st_size > 0:
            with self._lock:
                self.stats.skipped += 1
                self.stats.done_units += 1
            self.log(f'{desc}已存在，跳过：{target.name}')
            self._emit()
            return 0

        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + '.part')
        written = 0
        try:
            with self._request(url, headers=ASSET_HEADERS, stream=True, desc=desc) as response:
                expected = response.headers.get('Content-Length')
                expected_size = int(expected) if expected and expected.isdigit() else None
                with part.open('wb') as fp:
                    for chunk in response.iter_content(chunk_size=256 * 1024):
                        self._check_cancel()
                        if chunk:
                            fp.write(chunk)
                            written += len(chunk)
            if written == 0:
                raise RuntimeError('下载内容为空')
            if expected_size is not None and written != expected_size:
                raise RuntimeError(f'下载不完整（{written}/{expected_size} 字节）')
            os.replace(part, target)
        except BaseException:
            if part.exists():
                try:
                    part.unlink()
                except OSError:
                    pass
            raise
        with self._lock:
            self.stats.bytes += written
            self.stats.done_units += 1
        self._emit()
        return written

    def _download_image(self, url: str, folder: Path, stem: str, desc: str) -> None:
        """图片先取回内存判定真实格式再落盘（体积小，代价可忽略）。"""
        for suffix in ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp'):
            existing = folder / f'{stem}{suffix}'
            if self.opt.skip_existing and existing.exists() and existing.stat().st_size > 0:
                with self._lock:
                    self.stats.skipped += 1
                    self.stats.done_units += 1
                self.log(f'{desc}已存在，跳过：{existing.name}')
                self._emit()
                return
        response = self._request(url, headers=ASSET_HEADERS, desc=desc)
        payload = response.content
        if not payload:
            raise RuntimeError('图片内容为空')
        target = folder / f'{stem}{guess_image_suffix(payload, url)}'
        folder.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + '.part')
        tmp.write_bytes(payload)
        os.replace(tmp, target)
        with self._lock:
            self.stats.images += 1
            self.stats.bytes += len(payload)
            self.stats.done_units += 1
        self.log(f'{desc}完成：{target.name}（{human_size(len(payload))}）', 'success')
        self._emit()

    @staticmethod
    def video_urls(card_info: dict) -> list[str]:
        """优先无水印 video_list，为空回退 video_list_download；按路径去重 CDN 镜像。"""
        for key in ('video_list', 'video_list_download'):
            urls = card_info.get(key) or []
            unique: list[str] = []
            seen: set[str] = set()
            for url in urls:
                if not isinstance(url, str) or not url.startswith('http'):
                    continue
                path = urlparse(url).path
                if path not in seen:
                    seen.add(path)
                    unique.append(url)
            if unique:
                return unique
        return []

    # ---------- 单个收藏集 ----------

    def process_collection(self, act_id: str, lottery_id: str, index: int, total: int) -> None:
        self._check_cancel()
        self._emit(f'处理收藏集 {index}/{total}', force=True)
        detail = self.fetch_detail(act_id, lottery_id)
        data = detail['data']
        raw_name = data.get('name') or f'lottery_{lottery_id}'
        folder_name = sanitize_filename(raw_name, fallback=f'lottery_{lottery_id}')
        folder = self.opt.out_dir / folder_name
        if folder.exists() and not self.opt.skip_existing:
            folder = unique_path(folder)
        folder.mkdir(parents=True, exist_ok=True)

        if self.opt.save_raw:
            self._save_json(detail, folder / 'lottery_detail.json')

        with self._lock:
            self.stats.collections += 1
        self.log(f'[{index}/{total}] 收藏集「{raw_name}」→ {folder}')

        items = data.get('item_list') or []
        if not items:
            self.log(f'收藏集「{raw_name}」没有卡牌数据，已跳过', 'warn')
            self._emit(force=True)
            return

        if self.opt.only_data:
            with self._lock:
                self.stats.cards += len(items)
                self.stats.done_units += len(items)
            self.log(f'仅导出数据模式：已保存 {len(items)} 张卡牌的字段信息')
            self._emit(force=True)
            return

        used: dict[str, int] = {}
        for item in items:
            self._check_cancel()
            card_info = item.get('card_info') or {}
            card_name = str(card_info.get('card_name') or f'card_{item.get("item_id", "unknown")}')
            stem = sanitize_filename(card_name, fallback='card')
            used[stem] = used.get(stem, 0) + 1
            if used[stem] > 1:
                stem = f'{stem}_{used[stem]}'

            with self._lock:
                self.stats.cards += 1

            card_img = card_info.get('card_img')
            if isinstance(card_img, str) and card_img.startswith('http'):
                try:
                    self._download_image(card_img, folder, stem, f'图片「{card_name}」')
                except TaskCancelled:
                    raise
                except Exception as exc:
                    with self._lock:
                        self.stats.done_units += 1
                        self.stats.failures.append(f'{raw_name} / {card_name} 图片：{exc}')
                    self.log(f'图片「{card_name}」下载失败，已跳过：{exc}', 'error')
            else:
                with self._lock:
                    self.stats.done_units += 1
                self.log(f'卡牌「{card_name}」没有图片地址，已跳过', 'warn')

            if not self.opt.download_video:
                self._emit()
                continue
            videos = self.video_urls(card_info)
            for idx, video_url in enumerate(videos, start=1):
                self._check_cancel()
                suffix = '' if len(videos) == 1 else f'_{idx}'
                target = folder / f'{stem}{suffix}.mp4'
                try:
                    size = self._download_to(video_url, target, desc=f'视频「{card_name}」')
                    if size:
                        with self._lock:
                            self.stats.videos += 1
                        self.log(f'视频「{card_name}」完成：{target.name}（{human_size(size)}）', 'success')
                except TaskCancelled:
                    raise
                except Exception as exc:
                    with self._lock:
                        self.stats.done_units += 1
                        self.stats.failures.append(f'{raw_name} / {card_name} 视频：{exc}')
                    self.log(f'视频「{card_name}」下载失败，已跳过：{exc}', 'error')
            self._emit()

    def close(self) -> None:
        """释放会话连接（供轻量校验等短生命周期用途）。"""
        self.session.close()

    # ---------- 主流程 ----------

    def execute(self) -> Stats:
        try:
            self._emit('解析链接', force=True)
            act_id, lottery_id = self.resolve_act_info(self.opt.url)
            self.log(f'参数解析完成：act_id={act_id}' +
                     (f'，lottery_id={lottery_id}' if lottery_id else ''))

            if not is_writable_dir(self.opt.out_dir):
                raise RuntimeError(f'保存目录不可写，请更换目录：{self.opt.out_dir}')

            self._emit('获取活动信息', force=True)
            act_data = self.fetch_act(act_id)
            if self.opt.save_raw:
                self._save_json(act_data, self.opt.out_dir / 'act_basic.json')

            lottery_list = act_data['data']['lottery_list']
            title = act_data['data'].get('title') or act_data['data'].get('act_title') or ''
            if title:
                self.log(f'活动：{title}')

            if self.opt.scope == 'single':
                if not lottery_id:
                    raise RuntimeError('链接中没有 lottery_id，无法只下载单个收藏集；请改用「全部收藏集」。')
                targets = [lottery_id]
            else:
                targets = []
                for item in lottery_list:
                    lid = str(item.get('lottery_id') or '')
                    if lid and lid not in targets:
                        targets.append(lid)
                if lottery_id and lottery_id not in targets:
                    targets.insert(0, lottery_id)
                if not targets:
                    raise RuntimeError('活动信息中没有可用的 lottery_id。')

            self.log(f'共 {len(targets)} 个收藏集待处理；B站限速时速度可能偏慢，请耐心等待。')
            self._estimate_total(act_id, targets)

            for index, lid in enumerate(targets, start=1):
                self._check_cancel()
                try:
                    self.process_collection(act_id, lid, index, len(targets))
                except TaskCancelled:
                    raise
                except Exception as exc:
                    with self._lock:
                        self.stats.failures.append(f'收藏集 {lid}：{exc}')
                    self.log(f'收藏集 {lid} 处理失败，已跳过：{exc}', 'error')
                    self._emit(force=True)

            if self.opt.make_zip:
                self._check_cancel()
                self._make_zip()

            self._emit('完成', force=True)
            return self.stats
        finally:
            self.session.close()

    def _estimate_total(self, act_id: str, targets: list[str]) -> None:
        """预读各收藏集详情用于统计总量，结果进缓存供后续复用。"""
        total = 0
        for index, lid in enumerate(targets, start=1):
            self._check_cancel()
            self._emit(f'统计卡牌 {index}/{len(targets)}', force=True)
            try:
                detail = self.fetch_detail(act_id, lid)
            except TaskCancelled:
                raise
            except Exception as exc:
                self.log(f'收藏集 {lid} 预读失败（稍后仍会尝试）：{exc}', 'warn')
                continue
            for item in detail['data'].get('item_list') or []:
                total += 1
                if not self.opt.only_data and self.opt.download_video:
                    total += len(self.video_urls(item.get('card_info') or {}))
        self.stats.total_units = total
        self._emit(force=True)

    def _make_zip(self) -> None:
        self._emit('打包 ZIP', force=True)
        zip_path = self.opt.out_dir.parent / f'{self.opt.out_dir.name}.zip'
        try:
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                for path in sorted(self.opt.out_dir.rglob('*')):
                    if path.is_file() and not path.name.endswith(('.part', '.tmp')):
                        zf.write(path, path.relative_to(self.opt.out_dir.parent))
            self.log(f'已打包：{zip_path}', 'success')
        except Exception as exc:
            self.stats.failures.append(f'打包 ZIP：{exc}')
            self.log(f'打包 ZIP 失败：{exc}', 'error')


def read_system_clipboard() -> str:
    """读取系统剪贴板文本（桌面窗口模式使用）。在工作线程中调用。

    剪贴板为空、内容不是文本或读取失败时抛出带可读原因的异常。
    """
    import tkinter
    root = tkinter.Tk()
    root.withdraw()
    try:
        try:
            text = root.clipboard_get()
        except tkinter.TclError as exc:
            raise RuntimeError('剪贴板为空或内容不是文本，请先复制收藏集链接') from exc
        return str(text)
    finally:
        root.destroy()


def validate_collection_link(raw: str) -> dict:
    """校验链接是否对应有效收藏集。在工作线程中调用。

    返回 {'ok': bool, 'title': str, 'count': int, 'names': list[str], 'error': str}。
    ok=True 时 title 为活动名称、names 为收藏集名称列表；失败时 error 为可读原因。
    """
    result = {'ok': False, 'title': '', 'count': 0, 'names': [], 'error': ''}
    options = Options(url=raw, out_dir=Path('.'), retries=2, timeout=10)
    checker = Downloader(options, log=lambda *a, **k: None,
                         progress=lambda *a, **k: None,
                         cancel_event=threading.Event())
    try:
        act_id, lottery_id = checker.resolve_act_info(raw)
        act_data = checker.fetch_act(act_id)
        data = act_data['data']
        result['title'] = str(data.get('title') or data.get('act_title') or f'活动 {act_id}')
        lids: list[str] = []
        for item in data.get('lottery_list') or []:
            lid = str(item.get('lottery_id') or '')
            if lid and lid not in lids:
                lids.append(lid)
        if lottery_id:
            if lottery_id not in lids:
                result['error'] = '链接指向的收藏集不在该活动中，可能已被移除或链接有误'
                return result
            lids = [lottery_id]  # 链接指向单个收藏集时只预览它
        result['count'] = len(lids)
        for lid in lids[:5]:  # 最多预览前 5 个名称，避免过多请求
            try:
                detail = checker.fetch_detail(act_id, lid)
                name = detail['data'].get('name') or f'收藏集 {lid}'
                result['names'].append(str(name))
            except Exception:
                result['names'].append(f'收藏集 {lid}')
        result['ok'] = True
        return result
    except Exception as exc:
        result['error'] = str(exc)
        return result
    finally:
        checker.close()


# ===================== 界面层 =====================

class TaskState:
    """单个浏览器会话的任务状态。"""

    def __init__(self) -> None:
        self.cancel_event = threading.Event()
        self.running = False
        self.logs: list[tuple[str, str, str]] = []
        self.events: queue.Queue = queue.Queue()
        self.result_dir: Path | None = None
        self.stats: Stats | None = None
        self.qr_image_name: str = ''
        self.qr_url: str = ''
        self.preview_src: str = ''
        self.link_check_seq: int = 0


def get_state() -> TaskState:
    state = app.storage.client.get('task_state')
    if state is None:
        state = TaskState()
        app.storage.client['task_state'] = state
    return state


def default_out_dir() -> str:
    saved = app.storage.general.get('out_dir')
    if saved:
        return str(saved)
    return str(Path.home() / 'Downloads' / DEFAULT_SUBDIR)


@ui.page('/')
def index() -> None:
    state = get_state()
    ui.colors(primary='#fb7299', secondary='#23ade5', positive='#2ecc71',
              negative='#e74c3c', warning='#f39c12', info='#23ade5')
    ui.add_head_html('''
    <style>
      body { font-family: "Microsoft YaHei", "PingFang SC", system-ui, sans-serif; }
      .app-card { border-radius: 14px; }
      .mono { font-family: Consolas, "Courier New", monospace; }
      .nicegui-log { font-family: Consolas, "Courier New", monospace; font-size: 12.5px; }
      .log-success { color: #2ecc71; }
      .log-warn { color: #f39c12; }
      .log-error { color: #ff6b6b; }
      .soft-hint { color: #888; font-size: 12px; }
    </style>
    ''')

    dark = ui.dark_mode(value=bool(app.storage.general.get('dark', False)))

    with ui.header().classes('items-center justify-between q-px-md'):
        with ui.row().classes('items-center gap-2'):
            ui.icon('collections_bookmark').classes('text-2xl')
            ui.label(APP_TITLE).classes('text-lg font-bold')
            ui.badge(f'v{VERSION}', color='white', text_color='primary').classes('text-xs')
        with ui.row().classes('items-center gap-1'):
            ui.link('项目地址', GITHUB_URL, new_tab=True).classes('text-white text-sm')
            theme_btn = ui.button(icon='dark_mode').props('flat round color=white') \
                .tooltip('切换深色/浅色')

    def toggle_dark() -> None:
        dark.toggle()
        app.storage.general['dark'] = bool(dark.value)
        theme_btn.props(f'icon={"light_mode" if dark.value else "dark_mode"}')

    theme_btn.on_click(toggle_dark)
    if dark.value:
        theme_btn.props('icon=light_mode')

    with ui.column().classes('w-full max-w-6xl mx-auto q-pa-md gap-4'):
        # ---------- 输入区 ----------
        with ui.card().classes('w-full app-card q-pa-md'):
            ui.label('1. 输入收藏集来源').classes('text-base font-bold q-mb-sm')
            with ui.tabs().classes('w-full') as source_tabs:
                tab_url = ui.tab('粘贴链接', icon='link')
                tab_qr = ui.tab('二维码图片', icon='qr_code_scanner')
            with ui.tab_panels(source_tabs, value=tab_url).classes('w-full'):
                with ui.tab_panel(tab_url):
                    url_input = ui.textarea(
                        '收藏集链接 / 分享文案',
                        placeholder='可直接粘贴 B站分享文案，程序会自动提取其中的链接',
                    ).classes('w-full').props('outlined rows=3 autogrow')
                    with ui.row().classes('items-center gap-3 w-full'):
                        ui.label('支持完整分享链接、b23.tv 短链，以及带标题表情的整段分享文案。') \
                            .classes('soft-hint')
                        paste_btn = ui.button('从剪贴板粘贴', icon='content_paste') \
                            .props('outline dense size=sm color=primary') \
                            .tooltip('读取剪贴板中的分享文案并填入上方输入框')
                    link_check = ui.label('').classes('text-sm q-mt-xs')
                with ui.tab_panel(tab_qr):
                    if not QR_READY:
                        ui.label(f'二维码识别依赖不可用：{QR_IMPORT_ERROR}') \
                            .classes('text-negative text-sm')
                    with ui.row().classes('items-center gap-3 w-full'):
                        upload = ui.upload(
                            label='选择或拖入含二维码的图片',
                            auto_upload=True, max_files=1, max_file_size=12 * 1024 * 1024,
                        ).props('accept=".png,.jpg,.jpeg,.bmp,.webp" flat bordered') \
                            .classes('max-w-md')
                        qr_status = ui.label('未选择图片').classes('soft-hint')
                    qr_preview = ui.image().classes('max-h-40 rounded').style('display:none')
                    qr_result = ui.label('').classes('text-sm mono')

                    async def on_upload(e) -> None:
                        try:
                            payload = await e.file.read()
                            state.qr_image_name = e.file.name
                            qr_status.text = f'已选择：{e.file.name}（{human_size(len(payload))}）'
                            suffix = Path(e.file.name).suffix.lower()
                            mime = {'.jpg': 'jpeg', '.jpeg': 'jpeg', '.png': 'png',
                                    '.bmp': 'bmp', '.webp': 'webp'}.get(suffix, 'png')
                            state.preview_src = (
                                f'data:image/{mime};base64,' + base64.b64encode(payload).decode())
                            qr_preview.set_source(state.preview_src)
                            qr_preview.style('display:block')
                            qr_result.text = '正在识别…'
                            texts = await run.io_bound(decode_qr_from_bytes, payload)
                            if not texts:
                                state.qr_url = ''
                                qr_result.text = '未识别到二维码，请换一张更清晰的图片'
                                ui.notify('未识别到二维码', type='warning')
                                return
                            state.qr_url = pick_url_from_qr(texts)
                            qr_result.text = f'识别结果：{state.qr_url}'
                            ui.notify('二维码识别成功', type='positive')
                        except Exception as exc:
                            state.qr_url = ''
                            qr_result.text = f'识别失败：{exc}'
                            ui.notify(f'识别失败：{exc}', type='negative', multi_line=True)

                    upload.on_upload(on_upload)
                    upload.on('rejected', lambda e: ui.notify(
                        f'文件被拒绝：{getattr(e, "args", e)}', type='negative'))

        # ---------- 选项区 ----------
        with ui.card().classes('w-full app-card q-pa-md'):
            ui.label('2. 下载选项').classes('text-base font-bold q-mb-sm')
            with ui.row().classes('w-full items-end gap-4'):
                out_input = ui.input('保存目录', value=default_out_dir()) \
                    .classes('flex-grow min-w-[320px]').props('outlined clearable')
                ui.button('选目录', icon='folder_open').props('outline') \
                    .on_click(lambda: pick_dir())
                ui.button('打开目录', icon='launch').props('outline') \
                    .on_click(lambda: open_dir())
            ui.label('目录不存在会自动创建；建议使用单独的文件夹，便于打包和整理。') \
                .classes('soft-hint')

            with ui.row().classes('w-full items-center gap-6 q-mt-sm'):
                scope = ui.select({'all': '活动下全部收藏集', 'single': '仅链接指向的收藏集'},
                                  label='下载范围', value='all').props('outlined').classes('w-56')
                retries_input = ui.number('失败重试次数', value=3, min=1, max=8, step=1) \
                    .props('outlined').classes('w-40').tooltip('网络不稳定时可调大')
                timeout_input = ui.number('超时（秒）', value=20, min=5, max=120, step=5) \
                    .props('outlined').classes('w-36')

            with ui.row().classes('w-full items-center gap-6 q-mt-xs'):
                only_data = ui.checkbox('仅导出数据为 JSON', value=False)
                video = ui.checkbox('下载动态卡视频（mp4，较大）', value=True)
                skip_existing = ui.checkbox('跳过已下载文件', value=True)
                save_raw = ui.checkbox('保存接口原始 JSON', value=True)
                make_zip = ui.checkbox('完成后打包为 ZIP', value=False)

            def sync_only_data() -> None:
                if only_data.value:
                    video.value = False
                    video.disable()
                else:
                    video.enable()

            only_data.on_value_change(sync_only_data)

            async def pick_dir() -> None:
                """调用本机目录对话框；不可用时提示手动填写。"""
                def ask() -> str:
                    import tkinter as tk
                    from tkinter import filedialog
                    root = tk.Tk()
                    root.withdraw()
                    root.attributes('-topmost', True)
                    try:
                        return filedialog.askdirectory(title='选择保存目录') or ''
                    finally:
                        root.destroy()
                try:
                    chosen = await run.io_bound(ask)
                    if chosen:
                        out_input.value = chosen
                        ui.notify(f'已选择：{chosen}', type='positive')
                except Exception as exc:
                    ui.notify(f'无法打开目录对话框（{exc}），请直接在输入框填写路径',
                              type='warning', multi_line=True)

            def open_dir() -> None:
                target = Path(out_input.value or '.').expanduser()
                if not target.exists():
                    ui.notify('目录还不存在，开始下载后会自动创建', type='warning')
                    return
                try:
                    open_in_explorer(target)
                except Exception as exc:
                    ui.notify(f'打开目录失败：{exc}', type='negative')

        # ---------- 执行区 ----------
        with ui.card().classes('w-full app-card q-pa-md'):
            ui.label('3. 开始下载').classes('text-base font-bold q-mb-sm')
            with ui.row().classes('items-center gap-3 w-full'):
                start_btn = ui.button('开始下载', icon='play_arrow') \
                    .props('color=primary size=lg unelevated')
                cancel_btn = ui.button('取消任务', icon='stop', color='negative') \
                    .props('outline size=lg')
                cancel_btn.disable()
                ui.space()
                stage_label = ui.label('空闲').classes('text-sm soft-hint')
            progress = ui.linear_progress(value=0, show_value=False).classes('w-full q-mt-sm')
            with ui.row().classes('w-full gap-4 q-mt-xs'):
                stat_labels = {
                    'collections': ui.label('收藏集 0'),
                    'cards': ui.label('卡牌 0'),
                    'images': ui.label('图片 0'),
                    'videos': ui.label('视频 0'),
                    'skipped': ui.label('跳过 0'),
                    'bytes': ui.label('0 B'),
                }
                for label in stat_labels.values():
                    label.classes('text-xs soft-hint')

            result_box = ui.column().classes('w-full q-mt-sm')
            fail_box = ui.column().classes('w-full')

            with ui.row().classes('items-center gap-2 q-mt-sm w-full'):
                ui.label('运行日志').classes('text-sm font-bold')
                ui.space()
                ui.button('清空', icon='delete_sweep').props('flat dense size=sm') \
                    .on_click(lambda: clear_log())
                ui.button('导出日志', icon='download').props('flat dense size=sm') \
                    .on_click(lambda: export_log())
            log_view = ui.log(max_lines=MAX_LOG_LINES).classes('w-full h-72 rounded')

        ui.label(f'作者：{AUTHOR}　·　图形化界面版 v{VERSION}').classes('soft-hint self-center')

    # ---------- 日志与进度 ----------

    def append_log(message: str, level: str = 'info') -> None:
        stamp = datetime.now().strftime('%H:%M:%S')
        state.logs.append((stamp, level, message))
        if len(state.logs) > MAX_LOG_LINES:
            del state.logs[:-MAX_LOG_LINES]
        css = f'log-{level}' if level in ('success', 'warn', 'error') else None
        log_view.push(f'[{stamp}] {message}', classes=css)

    def clear_log() -> None:
        state.logs.clear()
        log_view.clear()
        fail_box.clear()

    def export_log() -> None:
        if not state.logs:
            ui.notify('暂无日志可导出', type='warning')
            return
        content = '\n'.join(f'[{t}] [{lv.upper()}] {msg}' for t, lv, msg in state.logs)
        name = f'收藏集下载日志_{datetime.now():%Y%m%d_%H%M%S}.txt'
        ui.download(content.encode('utf-8'), filename=name)

    def render_stats(stats: Stats, stage: str) -> None:
        stage_label.text = stage
        stat_labels['collections'].text = f'收藏集 {stats.collections}'
        stat_labels['cards'].text = f'卡牌 {stats.cards}'
        stat_labels['images'].text = f'图片 {stats.images}'
        stat_labels['videos'].text = f'视频 {stats.videos}'
        stat_labels['skipped'].text = f'跳过 {stats.skipped}'
        stat_labels['bytes'].text = human_size(stats.bytes)
        if stats.total_units > 0:
            progress.value = min(1.0, stats.done_units / stats.total_units)
            progress.props('show-value')
        else:
            progress.value = 0

    def show_failures(stats: Stats) -> None:
        fail_box.clear()
        if not stats.failures:
            return
        with fail_box:
            with ui.expansion(f'失败项 {len(stats.failures)} 条（点击展开）',
                              icon='report_problem').classes('w-full text-warning'):
                for item in stats.failures:
                    ui.label(f'• {item}').classes('text-xs')

    def drain_events() -> None:
        """工作线程只入队，界面在自身上下文里刷新，避免跨线程操作 UI。"""
        for _ in range(200):
            try:
                kind, payload = state.events.get_nowait()
            except queue.Empty:
                return
            if kind == 'log':
                append_log(*payload)
            elif kind == 'progress':
                render_stats(*payload)

    ui.timer(0.2, drain_events)

    # ---------- 链接即时校验 ----------

    async def check_link_input() -> None:
        """输入停顿后校验链接：合法则预览收藏集名称，不合法提示重新输入。"""
        raw = (url_input.value or '').strip()
        state.link_check_seq += 1
        seq = state.link_check_seq
        if not raw:
            link_check.text = ''
            return
        if not (extract_urls(raw) or raw.startswith('b23.tv')):
            link_check.text = '未识别到链接，请粘贴完整的收藏集分享链接'
            link_check.classes(replace='text-sm q-mt-xs text-warning')
            return
        link_check.text = '正在校验链接…'
        link_check.classes(replace='text-sm q-mt-xs text-grey')
        result = await run.io_bound(validate_collection_link, raw)
        if seq != state.link_check_seq or (url_input.value or '').strip() != raw:
            return  # 输入已变化，丢弃过期结果
        if result['ok']:
            names = '、'.join(f'「{n}」' for n in result['names'])
            more = f" 等 {result['count']} 个收藏集" if result['count'] > len(result['names']) \
                else f"（共 {result['count']} 个收藏集）"
            link_check.text = f"✓ 链接有效：{result['title']}｜{names}{more}"
            link_check.classes(replace='text-sm q-mt-xs text-positive')
        else:
            link_check.text = f"✗ 链接无效：{result['error']}，请重新输入合法的收藏集链接"
            link_check.classes(replace='text-sm q-mt-xs text-negative')

    def schedule_link_check() -> None:
        """防抖：每次输入变化重新计时，停顿 0.6 秒后才发起校验。"""
        if hasattr(schedule_link_check, 'timer'):
            schedule_link_check.timer.cancel(with_current_invocation=True)
        schedule_link_check.timer = ui.timer(0.6, check_link_input, once=True)

    url_input.on_value_change(lambda e: schedule_link_check())

    # ---------- 剪贴板粘贴 ----------

    async def paste_from_clipboard() -> None:
        """读取剪贴板文本填入链接框；桌面窗口读系统剪贴板，浏览器读页面剪贴板。"""
        text: str | None = None
        if app.native.main_window is not None:
            try:
                text = await run.io_bound(read_system_clipboard)
            except Exception as exc:
                ui.notify(str(exc), type='warning', multi_line=True)
                return
        else:
            try:
                text = await ui.run_javascript(
                    'navigator.clipboard.readText()', timeout=5.0)
            except TimeoutError:
                ui.notify('读取剪贴板超时，请改用 Ctrl+V 直接粘贴', type='warning')
                return
            except Exception:
                ui.notify('浏览器不允许读取剪贴板（需 HTTPS 或授权），请改用 Ctrl+V 直接粘贴',
                          type='warning', multi_line=True)
                return
        text = (text or '').strip()
        if not text:
            ui.notify('剪贴板为空，请先复制收藏集分享链接', type='warning')
            return
        url_input.value = text
        ui.notify('已从剪贴板粘贴，正在校验链接…', type='info')
        schedule_link_check()

    paste_btn.on_click(paste_from_clipboard)

    # ---------- 任务控制 ----------

    def resolve_input_url() -> str:
        text = (url_input.value or '').strip()
        if text and (extract_urls(text) or text.startswith('b23.tv')):
            return text
        if state.qr_url:
            return state.qr_url
        if text:
            raise RuntimeError('填写的内容里没有找到链接，请检查是否粘贴完整。')
        raise RuntimeError('请先粘贴收藏集链接，或在「二维码图片」中上传一张二维码图片。')

    async def start() -> None:
        if state.running:
            ui.notify('已有任务正在运行', type='warning')
            return
        try:
            url = resolve_input_url()
        except Exception as exc:
            ui.notify(str(exc), type='negative', multi_line=True)
            return

        out_text = (out_input.value or '').strip().strip('"')
        if not out_text:
            ui.notify('请填写保存目录', type='negative')
            return
        out_dir = Path(out_text).expanduser()
        if not out_dir.is_absolute():
            out_dir = (Path.cwd() / out_dir).resolve()

        options = Options(
            url=url,
            out_dir=out_dir,
            scope=str(scope.value),
            only_data=bool(only_data.value),
            download_video=bool(video.value) and not only_data.value,
            skip_existing=bool(skip_existing.value),
            retries=int(retries_input.value or 3),
            timeout=int(timeout_input.value or 20),
            save_raw=bool(save_raw.value),
            make_zip=bool(make_zip.value),
        )

        app.storage.general['out_dir'] = str(out_dir)
        state.cancel_event = threading.Event()
        state.running = True
        state.result_dir = out_dir
        fail_box.clear()
        result_box.clear()
        progress.value = 0
        start_btn.disable()
        cancel_btn.enable()
        append_log('=' * 56)
        append_log(f'任务开始｜保存目录：{out_dir}')
        append_log(f'选项：范围={"全部" if options.scope == "all" else "单个"}，'
                   f'仅数据={options.only_data}，视频={options.download_video}，'
                   f'跳过已存在={options.skip_existing}')

        downloader = Downloader(
            options,
            log=lambda msg, level='info': state.events.put(('log', (msg, level))),
            progress=lambda st, stage: state.events.put(('progress', (st, stage))),
            cancel_event=state.cancel_event,
        )

        try:
            stats = await run.io_bound(downloader.execute)
            state.stats = stats
            drain_events()
            append_log('任务完成：' + stats.summary(), 'success')
            if stats.failures:
                append_log(f'有 {len(stats.failures)} 项失败，详见下方失败列表', 'warn')
                ui.notify(f'完成，但有 {len(stats.failures)} 项失败', type='warning')
            else:
                ui.notify('全部下载完成', type='positive')
            show_failures(stats)
            render_stats(stats, '完成')
            progress.value = 1.0
        except TaskCancelled:
            drain_events()
            append_log('任务已被用户取消，未完成的临时文件已清理', 'warn')
            ui.notify('任务已取消', type='warning')
            show_failures(downloader.stats)
            render_stats(downloader.stats, '已取消')
        except Exception as exc:
            drain_events()
            append_log(f'任务出错：{exc}', 'error')
            logging.error('任务失败\n%s', traceback.format_exc())
            ui.notify(f'任务出错：{exc}', type='negative', multi_line=True, close_button=True)
            show_failures(downloader.stats)
            render_stats(downloader.stats, '出错')
        finally:
            state.running = False
            start_btn.enable()
            cancel_btn.disable()
            # 任务结束（完成/取消/出错）后清空本次输入，避免下一个收藏集
            # 误用上一个链接或二维码；下载选项与保存目录保持不变。
            url_input.value = ''
            state.link_check_seq += 1  # 作废仍在途的链接校验结果
            link_check.text = ''
            state.qr_url = ''
            state.qr_image_name = ''
            state.preview_src = ''
            upload.reset()
            qr_status.text = '未选择图片'
            qr_result.text = ''
            qr_preview.set_source('')
            qr_preview.style('display:none')
            source_tabs.set_value(tab_url)
            append_log('已清空本次链接与二维码，可直接输入下一个收藏集', 'info')
            if state.result_dir and state.result_dir.exists():
                with result_box:
                    ui.button('打开结果目录', icon='folder_open').props('outline dense size=sm') \
                        .on_click(lambda: open_in_explorer(state.result_dir))

    def cancel() -> None:
        if not state.running:
            return
        state.cancel_event.set()
        append_log('已发出取消请求，正在安全停止…', 'warn')
        cancel_btn.disable()

    start_btn.on_click(start)
    cancel_btn.on_click(cancel)

    append_log(f'{APP_TITLE} v{VERSION} 已就绪（作者：{AUTHOR}）')
    if not QR_READY:
        append_log(f'二维码识别不可用：{QR_IMPORT_ERROR}', 'warn')


# ===================== 入口 =====================

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=f'{APP_TITLE}（Bilibili Collection Downloader）')
    parser.add_argument('--port', type=int, default=8770, help='本地服务端口，默认 8770')
    parser.add_argument('--host', default='127.0.0.1', help='监听地址，默认仅本机可访问')
    parser.add_argument('--native', action='store_true', help='以独立桌面窗口打开（需要 pywebview）')
    parser.add_argument('--no-browser', action='store_true', help='启动后不自动打开浏览器')
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    show: bool | str = False if (args.native or args.no_browser) else True
    try:
        ui.run(
            host=args.host,
            port=args.port,
            title=APP_TITLE,
            language='zh-CN',
            reload=False,
            show=show,
            native=args.native,
            window_size=(1100, 860) if args.native else None,
            favicon='🎴',
            show_welcome_message=False,
        )
    except KeyboardInterrupt:
        pass


if __name__ in {'__main__', '__mp_main__'}:
    main()
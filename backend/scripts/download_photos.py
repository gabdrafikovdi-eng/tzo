"""
Автономный CLI-скрипт для скачивания ВСЕХ фото и ВСЕХ видео товаров
с маркетплейсов: Wildberries, Ozon, Яндекс Маркет и Авито.

Запуск (из директории backend/):
    uv run python scripts/download_photos.py

Установка зависимостей:
    uv add httpx rich curl_cffi playwright
    uv run python -m playwright install chromium
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from curl_cffi import requests as curl_requests
from playwright.async_api import async_playwright

from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    TextColumn,
    TimeRemainingColumn,
)
from rich.prompt import Prompt
from rich.panel import Panel
from rich.table import Table

# ---------------------------------------------------------------------------
# Константы
# ---------------------------------------------------------------------------

REQUEST_TIMEOUT = 30.0
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
PROXY_URL = os.getenv("PROXY_URL")
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DOWNLOAD_ROOT = PROJECT_ROOT / "downloads"
FFMPEG_CMD = shutil.which("ffmpeg")

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".gif")
VIDEO_EXTS = (".mp4", ".mov", ".avi", ".mkv", ".webm", ".m3u8")

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "*/*",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8",
    "Referer": "https://www.google.com/",
}

IMAGE_URL_RE = re.compile(r'https?://[^"\'\\s<>]+')
DIGITS_RE = re.compile(r"\D")

console = Console()


# ---------------------------------------------------------------------------
# Вспомогательные утилиты
# ---------------------------------------------------------------------------

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_input(raw: str) -> Tuple[str, str, List[str]]:
    """
    Нормализует пользовательский ввод.
    Возвращает (normalized_id, original_input, warnings).
    Определяет маркетплейс по ссылке, если передан URL.
    """
    raw = raw.strip()
    warnings: List[str] = []

    # Avito ссылка: извлекаем ID из пути (последняя группа цифр до ?/#)
    m = re.search(r"avito\.ru([^\s?#]*)", raw)
    if m:
        path_digits = re.findall(r"\d+", m.group(1))
        if path_digits:
            return path_digits[-1], raw, warnings

    # Ozon ссылка: /product/<id>/ или /product/<slug>-<id>/
    m = re.search(r"ozon\.ru/product/[^\s?#]*?-(\d+)(?:/|\?|#|$)", raw)
    if m:
        return m.group(1), raw, warnings
    m = re.search(r"ozon\.ru/product/[^\s?#]*/(\d+)(?:/|\?|#|$)", raw)
    if m:
        return m.group(1), raw, warnings

    # Яндекс Маркет ссылка: /card/-/<sku> или /product/<sku>
    m = re.search(r"market\.yandex\.ru/(?:product|card)/-?/(\d+)", raw)
    if m:
        return m.group(1), raw, warnings
    m = re.search(r"market\.yandex\.ru/card/-/(\d+)", raw)
    if m:
        return m.group(1), raw, warnings

    # Wildberries ссылка: /catalog/<nm_id>/detail.aspx или /products/<nm_id>
    m = re.search(r"wildberries\.ru/(?:catalog|products)/(\d+)", raw)
    if m:
        return m.group(1), raw, warnings

    # Просто цифры — чистим
    digits = DIGITS_RE.sub("", raw)
    if digits != raw:
        non_digits = set(raw) - set(digits)
        warnings.append(
            f"В артикуле обнаружены нецифровые символы {sorted(non_digits)}; "
            f"нормализовано до {digits}"
        )
    if not digits:
        raise ValueError(f"Не удалось извлечь цифровой идентификатор из: {raw}")
    return digits, raw, warnings


def detect_marketplace_from_input(raw: str) -> Optional[str]:
    raw = raw.strip().lower()
    if "avito.ru" in raw:
        return "avito"
    if "ozon.ru" in raw:
        return "ozon"
    if "market.yandex.ru" in raw or "yandex.ru" in raw and "/card/" in raw:
        return "yandex_market"
    if "wildberries.ru" in raw:
        return "wildberries"
    return None


def file_ext_from_url(url: str) -> str:
    lower = url.lower()
    for ext in VIDEO_EXTS:
        if ext in lower:
            return ext
    for ext in IMAGE_EXTS:
        if ext in lower:
            return ext
    return ".jpg"


def is_video_url(url: str) -> bool:
    lower = url.lower()
    return any(ext in lower for ext in VIDEO_EXTS) or "m3u8" in lower


def is_image_url(url: str) -> bool:
    lower = url.lower()
    return any(ext in lower for ext in IMAGE_EXTS)


def dedupe_media(urls: List[str]) -> List[str]:
    """Убирает дубликаты URL, сохраняя порядок."""
    seen: set[str] = set()
    out: List[str] = []
    for u in urls:
        key = u.split("?")[0]
        if key not in seen:
            seen.add(key)
            out.append(u)
    return out


# ---------------------------------------------------------------------------
# Базовый класс
# ---------------------------------------------------------------------------

class BasePhotoDownloader:
    def __init__(
        self,
        marketplace: str,
        normalized_id: str,
        original_input: str,
        output_root: Path = DEFAULT_DOWNLOAD_ROOT,
    ) -> None:
        self.marketplace = marketplace
        self.normalized_id = normalized_id
        self.original_input = original_input
        self.output_root = Path(output_root)
        self.base_dir = self.output_root / self.marketplace / self.normalized_id
        self.photos_dir = self.base_dir / "photos"
        self.video_dir = self.base_dir / "video"
        self.manifest_path = self.base_dir / "manifest.json"
        self.media_entries: List[Dict[str, Any]] = []
        self.warnings: List[str] = []
        self.blocked: bool = False
        self.block_reason: Optional[str] = None
        self.status_code: Optional[int] = None
        self.client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self) -> "BasePhotoDownloader":
        self.client = httpx.AsyncClient(
            timeout=REQUEST_TIMEOUT,
            headers=HEADERS,
            proxy=PROXY_URL,
            follow_redirects=True,
        )
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self.client is not None:
            await self.client.aclose()
            self.client = None

    async def save_bytes(self, url: str, dest: Path) -> bool:
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            assert self.client is not None
            async with self.client.stream("GET", url) as resp:
                self.status_code = resp.status_code
                if resp.status_code == 404:
                    return False
                if resp.status_code in (403, 429):
                    self.blocked = True
                    self.block_reason = f"HTTP {resp.status_code} для {url}"
                    return False
                resp.raise_for_status()
                with dest.open("wb") as f:
                    async for chunk in resp.aiter_bytes(8192):
                        f.write(chunk)
            return True
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code if exc.response is not None else 0
            self.status_code = status
            if status in (403, 429):
                self.blocked = True
                self.block_reason = f"HTTP {status} при скачивании {url}"
                if PROXY_URL is None:
                    self.block_reason += " (подсказка: задайте PROXY_URL)"
            elif status != 404:
                self.block_reason = f"HTTP {status} при скачивании {url}"
            return False
        except Exception as exc:  # noqa: BLE001
            self.block_reason = f"Ошибка скачивания {url}: {exc}"
            return False

    def record(
        self,
        media_type: str,
        order: int,
        original_url: str,
        local_name: Optional[str],
        status: str,
        error: Optional[str] = None,
        local_path: Optional[str] = None,
    ) -> None:
        self.media_entries.append(
            {
                "type": media_type,
                "order": order,
                "original_url": original_url,
                "local_name": local_name,
                "local_path": local_path,
                "status": status,
                "error": error,
                "downloaded_at": now_iso(),
            }
        )

    def write_manifest(self) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        photos_ok = sum(1 for e in self.media_entries if e["type"] == "photo" and e["status"] == "ok")
        photos_skipped = sum(1 for e in self.media_entries if e["type"] == "photo" and e["status"] == "skipped")
        photos_failed = sum(1 for e in self.media_entries if e["type"] == "photo" and e["status"] == "failed")
        videos_ok = sum(1 for e in self.media_entries if e["type"] == "video" and e["status"] == "ok")
        videos_skipped = sum(1 for e in self.media_entries if e["type"] == "video" and e["status"] == "skipped")
        videos_failed = sum(1 for e in self.media_entries if e["type"] == "video" and e["status"] == "failed")

        manifest = {
            "marketplace": self.marketplace,
            "normalized_id": self.normalized_id,
            "original_input": self.original_input,
            "created_at": now_iso(),
            "warnings": self.warnings,
            "blocked": self.blocked,
            "block_reason": self.block_reason,
            "status_code": self.status_code,
            "summary": {
                "photos_ok": photos_ok,
                "photos_skipped": photos_skipped,
                "photos_failed": photos_failed,
                "videos_ok": videos_ok,
                "videos_skipped": videos_skipped,
                "videos_failed": videos_failed,
                "total_files": photos_ok + videos_ok,
            },
            "media": self.media_entries,
        }
        self.manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    async def download(self) -> List[Dict[str, Any]]:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Wildberries
# ---------------------------------------------------------------------------

class WBDownloader(BasePhotoDownloader):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)

    @staticmethod
    def _vol_part(nm_id: int) -> Tuple[int, int]:
        return nm_id // 100000, nm_id // 1000

    async def _probe_basket(self, host: str, nm_id: int, vol: int, part: int) -> Tuple[Optional[str], Optional[int]]:
        url = f"https://{host}.wbbasket.ru/vol{vol}/part{part}/{nm_id}/images/1.webp"
        try:
            assert self.client is not None
            resp = await self.client.get(url, timeout=6.0)
            if resp.status_code == 200:
                return host, resp.status_code
            return None, resp.status_code
        except Exception:
            return None, None

    async def _find_basket_host(self, nm_id: int) -> Tuple[Optional[str], Optional[int]]:
        """Динамическое определение basket-XX.wbbasket.ru без жёсткого лимита."""
        vol, part = self._vol_part(nm_id)
        hosts = [f"basket-{i:02d}" for i in range(1, 51)]
        results = await asyncio.gather(
            *[self._probe_basket(h, nm_id, vol, part) for h in hosts]
        )
        statuses = [s for _, s in results if s is not None]
        for host, status in results:
            if host:
                return host, status
        # Возвращаем наиболее частыйobserved статус для диагностики блокировки
        common_status = None
        if statuses:
            common_status = max(set(statuses), key=statuses.count)
        return None, common_status

    async def _wb_video_urls(self, nm_id: int, basket_host: Optional[str]) -> List[str]:
        """Попытка найти видео WB (рецензии/обзоры)."""
        urls: List[str] = []
        vol, part = self._vol_part(nm_id)
        if basket_host:
            candidates = [
                f"https://{basket_host}.wbbasket.ru/vol{vol}/part{part}/{nm_id}/videos/1.mp4",
                f"https://{basket_host}.wbbasket.ru/vol{vol}/part{part}/{nm_id}/video/1.mp4",
            ]
            for url in candidates:
                try:
                    assert self.client is not None
                    resp = await self.client.head(url, timeout=8.0)
                    if resp.status_code == 200:
                        urls.append(url)
                except Exception:
                    continue
        # WB API для видео рецензий
        try:
            assert self.client is not None
            resp = await self.client.get(
                f"https://feedbacks1.wb.ru/feedbacks/v1/{nm_id}", timeout=10.0
            )
            if resp.status_code == 200:
                data = resp.json()
                # best-effort извлечение ссылок на видео из JSON
                text = json.dumps(data, ensure_ascii=False)
                for m in IMAGE_URL_RE.finditer(text):
                    u = m.group(0)
                    if is_video_url(u) and "wb.ru" in u:
                        urls.append(u)
        except Exception:
            pass
        return dedupe_media(urls)

    async def download(self) -> List[Dict[str, Any]]:
        nm_id = int(self.normalized_id)
        saved_entries: List[Dict[str, Any]] = []

        basket_host, probe_status = await self._find_basket_host(nm_id)
        if not basket_host:
            self.blocked = True
            self.block_reason = f"Не удалось определить basket-хост для nm_id={nm_id} (пробные запросы вернули HTTP {probe_status or 'неизвестно'})"
            self.status_code = probe_status or 0
            self.write_manifest()
            return self.media_entries

        vol, part = self._vol_part(nm_id)
        order = 1

        # Фото
        count = 1
        while count <= 200:
            url = f"https://{basket_host}.wbbasket.ru/vol{vol}/part{part}/{nm_id}/images/{count}.webp"
            ext = ".webp"
            local_name = f"{count:02d}{ext}"
            dest = self.photos_dir / local_name
            ok = await self.save_bytes(url, dest)
            if not ok:
                if count == 1:
                    # ничего не скачалось — возможно блокировка или неверный хост
                    break
                # Первый 404 означает конец галереи — не прокручиваем холостые запросы до 200
                if self.status_code == 404:
                    break
                self.record("photo", count, url, local_name, "skipped", self.block_reason or "404")
                count += 1
                continue
            self.record("photo", count, url, local_name, "ok", local_path=str(dest))
            saved_entries.append(self.media_entries[-1])
            count += 1

        # Видео
        video_urls = await self._wb_video_urls(nm_id, basket_host)
        for idx, url in enumerate(video_urls, start=1):
            ext = file_ext_from_url(url)
            local_name = f"video_{idx:02d}{ext}"
            dest = self.video_dir / local_name
            ok = await self.save_bytes(url, dest)
            if not ok:
                self.record("video", idx, url, local_name, "skipped", self.block_reason or "404")
                continue
            self.record("video", idx, url, local_name, "ok", local_path=str(dest))

        self.write_manifest()
        return self.media_entries


# ---------------------------------------------------------------------------
# Ozon
# ---------------------------------------------------------------------------

class OzonDownloader(BasePhotoDownloader):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)

    @staticmethod
    def _extract_ozon_media(text: str) -> Tuple[List[str], List[str]]:
        photos: List[str] = []
        videos: List[str] = []
        for m in IMAGE_URL_RE.finditer(text):
            u = m.group(0).replace("\\/", "/").replace("\\u0026", "&").rstrip('",;}]\\')
            if "ozon" not in u:
                continue
            if "/files/" not in u and "/multimedia/" not in u:
                continue
            u = re.sub(r"/wc\d+/", "/wc2000/", u)
            if is_video_url(u):
                videos.append(u)
            elif is_image_url(u):
                photos.append(u)
        return dedupe_media(photos), dedupe_media(videos)

    async def _ozon_via_curl(self, article: str) -> Tuple[List[str], List[str], Optional[int], Optional[str]]:
        photos: List[str] = []
        videos: List[str] = []
        status: Optional[int] = None
        block_reason: Optional[str] = None
        try:
            async with curl_requests.AsyncSession(
                impersonate="chrome",
                headers=HEADERS,
                proxies={"https": PROXY_URL} if PROXY_URL else None,
            ) as sess:
                url = f"https://www.ozon.ru/api/entrypoint-api.bx/page/json/v2?url=/product/{article}/"
                resp = await sess.get(url, timeout=REQUEST_TIMEOUT)
                status = resp.status_code
                if resp.status_code == 200:
                    photos, videos = self._extract_ozon_media(resp.text)
                elif resp.status_code in (403, 429):
                    block_reason = f"HTTP {resp.status_code} (антибот/капча Ozon)"
                    if PROXY_URL is None:
                        block_reason += "; подсказка: задайте PROXY_URL"
                else:
                    block_reason = f"HTTP {resp.status_code}"
        except Exception as exc:  # noqa: BLE001
            block_reason = f"curl_cffi ошибка: {exc}"
        return photos, videos, status, block_reason

    async def _ozon_via_playwright(self, article: str) -> Tuple[List[str], List[str]]:
        photos: List[str] = []
        videos: List[str] = []
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"]
                )
                context = await browser.new_context(
                    user_agent=USER_AGENT,
                    locale="ru-RU",
                    viewport={"width": 1280, "height": 800},
                )
                await context.add_init_script(
                    "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
                )
                page = await context.new_page()
                await page.goto(
                    f"https://www.ozon.ru/product/{article}/",
                    timeout=REQUEST_TIMEOUT * 1000,
                    wait_until="domcontentloaded",
                )
                await page.wait_for_timeout(4000)
                content = await page.content()
                photos, videos = self._extract_ozon_media(content)
                await browser.close()
        except Exception as exc:  # noqa: BLE001
            self.warnings.append(f"Ozon playwright ошибка: {exc}")
        return photos, videos

    async def download(self) -> List[Dict[str, Any]]:
        article = self.normalized_id
        photos: List[str] = []
        videos: List[str] = []
        status: Optional[int] = None
        block_reason: Optional[str] = None

        photos, videos, status, block_reason = await self._ozon_via_curl(article)
        self.status_code = status
        if block_reason:
            self.block_reason = block_reason
            self.blocked = True

        if not photos and not videos:
            p2, v2 = await self._ozon_via_playwright(article)
            photos = p2 or photos
            videos = v2 or videos

        order = 1
        for url in photos:
            ext = file_ext_from_url(url)
            local_name = f"{order:02d}{ext}"
            dest = self.photos_dir / local_name
            ok = await self.save_bytes(url, dest)
            if not ok:
                self.record("photo", order, url, local_name, "skipped", self.block_reason or "404")
            else:
                self.record("photo", order, url, local_name, "ok", local_path=str(dest))
            order += 1

        for idx, url in enumerate(videos, start=1):
            ext = file_ext_from_url(url)
            local_name = f"video_{idx:02d}{ext}"
            dest = self.video_dir / local_name
            ok = await self.save_bytes(url, dest)
            if not ok:
                self.record("video", idx, url, local_name, "skipped", self.block_reason or "404")
            else:
                self.record("video", idx, url, local_name, "ok", local_path=str(dest))

        self.write_manifest()
        return self.media_entries


# ---------------------------------------------------------------------------
# Яндекс Маркет
# ---------------------------------------------------------------------------

class YandexMarketDownloader(BasePhotoDownloader):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)

    @staticmethod
    def _extract_yandex_media(text: str) -> Tuple[List[str], List[str]]:
        photos: List[str] = []
        videos: List[str] = []
        for m in IMAGE_URL_RE.finditer(text):
            u = m.group(0).replace("\\/", "/").replace("\\u0026", "&").rstrip('",;}]\\')
            if "yandex.ru" not in u and "yastatic.net" not in u:
                continue
            if any(skip in u.lower() for skip in ("icon", "logo", "sprite", "favicon", "avatar")):
                continue
            if "/orig" not in u:
                u = re.sub(r"/(?:thumb|preview|size|watermark)/", "/orig/", u)
            if is_video_url(u):
                videos.append(u)
            elif is_image_url(u):
                photos.append(u)
        return dedupe_media(photos), dedupe_media(videos)

    async def _market_via_playwright(self, sku: str) -> Tuple[List[str], List[str], Optional[int], Optional[str]]:
        photos: List[str] = []
        videos: List[str] = []
        status: Optional[int] = None
        block_reason: Optional[str] = None
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"]
                )
                context = await browser.new_context(
                    user_agent=USER_AGENT,
                    locale="ru-RU",
                    viewport={"width": 1280, "height": 800},
                )
                await context.add_init_script(
                    "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
                )
                page = await context.new_page()
                try:
                    resp = await page.goto(
                        f"https://market.yandex.ru/card/-/{sku}",
                        timeout=REQUEST_TIMEOUT * 1000,
                        wait_until="domcontentloaded",
                    )
                    status = resp.status if resp else None
                except Exception as exc:
                    block_reason = f"playwright навигация: {exc}"
                await page.wait_for_timeout(5000)
                content = await page.content()
                photos, videos = self._extract_yandex_media(content)
                m = re.search(r"__INITIAL_STATE__\s*=\s*(\{.*?\});?</script>", content, re.DOTALL)
                if m:
                    p2, v2 = self._extract_yandex_media(m.group(1))
                    photos.extend(p2)
                    videos.extend(v2)
                await browser.close()
        except Exception as exc:  # noqa: BLE001
            block_reason = f"playwright ошибка: {exc}"
        return dedupe_media(photos), dedupe_media(videos), status, block_reason

    async def download(self) -> List[Dict[str, Any]]:
        sku = self.normalized_id
        photos, videos, status, block_reason = await self._market_via_playwright(sku)
        self.status_code = status
        if block_reason:
            self.block_reason = block_reason
            self.blocked = True
        if not photos and not videos and not self.blocked:
            self.blocked = True
            self.block_reason = "Не извлечены фото/видео из DOM/JSON"

        order = 1
        for url in photos:
            ext = file_ext_from_url(url)
            local_name = f"{order:02d}{ext}"
            dest = self.photos_dir / local_name
            ok = await self.save_bytes(url, dest)
            if not ok:
                self.record("photo", order, url, local_name, "skipped", self.block_reason or "404")
            else:
                self.record("photo", order, url, local_name, "ok", local_path=str(dest))
            order += 1

        for idx, url in enumerate(videos, start=1):
            ext = file_ext_from_url(url)
            local_name = f"video_{idx:02d}{ext}"
            dest = self.video_dir / local_name
            ok = await self.save_bytes(url, dest)
            if not ok:
                self.record("video", idx, url, local_name, "skipped", self.block_reason or "404")
            else:
                self.record("video", idx, url, local_name, "ok", local_path=str(dest))

        self.write_manifest()
        return self.media_entries


# ---------------------------------------------------------------------------
# Авито
# ---------------------------------------------------------------------------

class AvitoDownloader(BasePhotoDownloader):
    _IMPERSONATE_LIST = ["chrome124", "chrome123", "safari17_0", "safari15_5"]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)

    @staticmethod
    def _extract_avito_media(text: str) -> Tuple[List[str], List[str]]:
        photos: List[str] = []
        videos: List[str] = []
        for m in IMAGE_URL_RE.finditer(text):
            u = m.group(0).replace("\\/", "/").replace("\\u0026", "&").rstrip('",;}]\\')
            if "avito" not in u:
                continue
            if any(skip in u.lower() for skip in ("icon", "logo", "sprite", "favicon", "avatar")):
                continue
            if is_video_url(u):
                videos.append(u)
            elif is_image_url(u):
                photos.append(u)
        return dedupe_media(photos), dedupe_media(videos)

    async def _avito_via_curl(self, item_id: str) -> Tuple[List[str], List[str], Optional[int], Optional[str]]:
        photos: List[str] = []
        videos: List[str] = []
        status: Optional[int] = None
        block_reason: Optional[str] = None
        last_exc: Optional[Exception] = None

        for impersonate in self._IMPERSONATE_LIST:
            try:
                async with curl_requests.AsyncSession(
                    impersonate=impersonate,
                    headers=HEADERS,
                    proxies={"https": PROXY_URL} if PROXY_URL else None,
                ) as sess:
                    url = f"https://www.avito.ru/items/{item_id}"
                    resp = await sess.get(url, timeout=REQUEST_TIMEOUT)
                    status = resp.status_code
                    if resp.status_code == 200:
                        photos, videos = self._extract_avito_media(resp.text)
                        if photos or videos:
                            return photos, videos, status, None
                    elif resp.status_code in (403, 429):
                        block_reason = f"HTTP {resp.status_code} ({impersonate})"
                        if PROXY_URL is None:
                            block_reason += "; подсказка: задайте PROXY_URL"
                    else:
                        block_reason = f"HTTP {resp.status_code} ({impersonate})"
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
        if not photos and not videos and last_exc is not None:
            block_reason = (block_reason or "") + f" последняя ошибка: {last_exc}"
        return photos, videos, status, block_reason

    async def download(self) -> List[Dict[str, Any]]:
        item_id = self.normalized_id
        photos, videos, status, block_reason = await self._avito_via_curl(item_id)
        self.status_code = status
        if block_reason:
            self.block_reason = block_reason
            self.blocked = True
        if not photos and not videos and not self.blocked:
            self.blocked = True
            self.block_reason = "Не извлечены фото/видео из HTML"

        order = 1
        for url in photos:
            ext = file_ext_from_url(url)
            local_name = f"{order:02d}{ext}"
            dest = self.photos_dir / local_name
            ok = await self.save_bytes(url, dest)
            if not ok:
                self.record("photo", order, url, local_name, "skipped", self.block_reason or "404")
            else:
                self.record("photo", order, url, local_name, "ok", local_path=str(dest))
            order += 1

        for idx, url in enumerate(videos, start=1):
            ext = file_ext_from_url(url)
            local_name = f"video_{idx:02d}{ext}"
            dest = self.video_dir / local_name
            ok = await self.save_bytes(url, dest)
            if not ok:
                self.record("video", idx, url, local_name, "skipped", self.block_reason or "404")
            else:
                self.record("video", idx, url, local_name, "ok", local_path=str(dest))

        self.write_manifest()
        return self.media_entries


# ---------------------------------------------------------------------------
# Хелперы скачивания видео (ffmpeg для HLS)
# ---------------------------------------------------------------------------

async def download_hls_video(url: str, dest: Path, timeout: float = REQUEST_TIMEOUT) -> bool:
    if FFMPEG_CMD is None:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = await asyncio.create_subprocess_exec(
            FFMPEG_CMD, "-y", "-i", url, "-c", "copy", str(dest),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await asyncio.wait_for(proc.wait(), timeout=timeout)
        return proc.returncode == 0 and dest.exists()
    except Exception:
        return False


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

MARKETPLACES: Dict[str, Tuple[str, type[BasePhotoDownloader]]] = {
    "1": ("wildberries", WBDownloader),
    "2": ("ozon", OzonDownloader),
    "3": ("yandex_market", YandexMarketDownloader),
    "4": ("avito", AvitoDownloader),
}

NAME_TO_DOWNLOADER: Dict[str, type[BasePhotoDownloader]] = {
    name: cls for _, (name, cls) in MARKETPLACES.items()
}


async def run_downloader(
    downloader_cls: type[BasePhotoDownloader],
    marketplace: str,
    normalized_id: str,
    original_input: str,
) -> List[Dict[str, Any]]:
    async with downloader_cls(
        marketplace=marketplace,
        normalized_id=normalized_id,
        original_input=original_input,
    ) as dl:
        return await dl.download()


def run_single(
    marketplace: str,
    downloader_cls: type[BasePhotoDownloader],
    normalized_id: str,
    original_input: str,
) -> None:
    entries = asyncio.run(
        run_downloader(downloader_cls, marketplace, normalized_id, original_input)
    )
    manifest_path = DEFAULT_DOWNLOAD_ROOT / marketplace / normalized_id / "manifest.json"
    warnings: List[str] = []
    blocked = False
    block_reason: Optional[str] = None
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        warnings = manifest.get("warnings", [])
        blocked = manifest.get("blocked", False)
        block_reason = manifest.get("block_reason")
    print_manifest_summary(marketplace, normalized_id, entries, warnings, blocked, block_reason)


def print_manifest_summary(marketplace: str, normalized_id: str, entries: List[Dict[str, Any]], warnings: List[str], blocked: bool, block_reason: Optional[str]) -> None:
    console.print()
    table = Table(title=f"Сводка медиа — {marketplace} / {normalized_id}", show_lines=True)
    table.add_column("Тип", style="cyan")
    table.add_column("№", style="white", justify="right")
    table.add_column("Имя файла", style="white")
    table.add_column("Статус", style="bold")
    table.add_column("Ошибка / причина", style="red")

    photos = [e for e in entries if e["type"] == "photo"]
    videos = [e for e in entries if e["type"] == "video"]

    for e in photos:
        status_style = "green" if e["status"] == "ok" else ("yellow" if e["status"] == "skipped" else "red")
        table.add_row("Фото", str(e["order"]), e["local_name"] or "-", f"[{status_style}]{e['status']}[/{status_style}]", e["error"] or "-")

    for e in videos:
        status_style = "green" if e["status"] == "ok" else ("yellow" if e["status"] == "skipped" else "red")
        table.add_row("Видео", str(e["order"]), e["local_name"] or "-", f"[{status_style}]{e['status']}[/{status_style}]", e["error"] or "-")

    console.print(table)
    ok_count = sum(1 for e in entries if e["status"] == "ok")
    skip_count = sum(1 for e in entries if e["status"] == "skipped")
    fail_count = sum(1 for e in entries if e["status"] == "failed")
    console.print(f"[green]Успешно: {ok_count}[/green]  [yellow]Пропущено: {skip_count}[/yellow]  [red]Ошибок: {fail_count}[/red]")
    if warnings:
        for w in warnings:
            console.print(f"[yellow]Предупреждение: {w}[/yellow]")
    if blocked:
        console.print(f"[red]БЛОКИРОВКА: {block_reason}[/red]")
    console.print(f"Манифест: downloads/{marketplace}/{normalized_id}/manifest.json")
    console.print()


def main() -> None:
    console.print(Panel.fit("[bold magenta]Скачивание фото и видео товаров с маркетплейсов[/bold magenta]"))
    if FFMPEG_CMD is None:
        console.print("[yellow]ffmpeg не найден в PATH. HLS/m3u8 видео не смогут быть скачаны через ffmpeg.[/yellow]")

    while True:
        console.print()
        console.print("1. Wildberries")
        console.print("2. Ozon")
        console.print("3. Яндекс Маркет")
        console.print("4. Авито")
        console.print("0. Выход")
        try:
            choice = Prompt.ask("Выберите площадку", choices=["0", "1", "2", "3", "4"], default="1")
        except (EOFError, KeyboardInterrupt):
            console.print("\n[yellow]Завершение работы.[/yellow]")
            return
        if choice == "0":
            console.print("[yellow]Выход.[/yellow]")
            return

        marketplace, _ = MARKETPLACES[choice]
        try:
            raw = Prompt.ask(f"[bold]Введите артикул/ID/SKU или полную ссылку для {marketplace}[/bold]")
        except (EOFError, KeyboardInterrupt):
            console.print("\n[yellow]Возврат в меню.[/yellow]")
            continue

        # Автоопределение маркетплейса по ссылке, если пользователь選ил не ту
        detected = detect_marketplace_from_input(raw)
        if detected and detected != marketplace:
            console.print(f"[yellow]По ссылке определён маркетплейс: {detected}. Используем его.[/yellow]")
            marketplace = detected

        try:
            normalized_id, original_input, warnings = normalize_input(raw)
        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            continue

        console.print(f"[cyan]Нормализованный идентификатор: {normalized_id}[/cyan]")
        if warnings:
            for w in warnings:
                console.print(f"[yellow]{w}[/yellow]")

        downloader_cls = NAME_TO_DOWNLOADER[marketplace]
        run_single(marketplace, downloader_cls, normalized_id, original_input)

        try:
            again = Prompt.ask("Новый ввод или возврат в меню?", choices=["н", "м"], default="м")
        except (EOFError, KeyboardInterrupt):
            console.print("\n[yellow]Возврат в меню.[/yellow]")
            continue
        if again == "м":
            continue


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[yellow]Завершение работы.[/yellow]")
        sys.exit(0)

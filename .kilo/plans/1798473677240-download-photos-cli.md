# План: автономный CLI-скрипт скачивания фото товаров (WB / Ozon / Яндекс Маркет / Авито)

## Цель
Создать один автономный файл `backend/scripts/download_photos.py`, который после копирования и установки пакетов запускается командой `python scripts/download_photos.py` и интерактивно скачивает фотографии товаров с четырёх маркетплейсов в папку `downloads/<marktplace>/<артикул>/N.jpg|N.webp`.

## Целевой файл
`backend/scripts/download_photos.py` (рядом с существующим `backend/scripts/seed_test_data.py`). Никаких дополнительных `.py`-модулей, конфигов или соседних файлов.

## Контекст проекта
- Проект: FastAPI бэкенд, `backend/pyproject.toml` (requires-python >=3.15).
- Уже есть dev-зависимость `httpx>=0.29.0`; `rich`, `questionary`, `curl_cffi`, `playwright` НЕ указаны в `pyproject.toml` — нужно доустановить.
- Python-окружение: `backend/.venv` (Windows PowerShell).
- Существующая конвенция скриптов: `async def main()` + `if __name__ == "__main__": asyncio.run(main())` (см. `seed_test_data.py`).

## Решенные дизайн-решения
1. **Единый файл** — весь код внутри `download_photos.py`: импорты/константы → `BasePhotoDownloader` → 4 парсера → CLI/`main()`.
2. **Базовый класс `BasePhotoDownloader`** — `pathlib.Path` для папок, единый интерфейс `async def download(self, article: str) -> list[Path]`, вспомогательное асинхронное/потоковое сохранение файла на диск.
3. **TUI** — `rich` alone (`Console`, `Prompt.ask`, `Progress`, `Panel`, `Table` для сводки). Один дополнительный пакет вместо `rich`+`questionary`.
4. **Скачивание полностью async** — `asyncio` + `httpx.AsyncClient` (WB), `curl_cffi.AsyncSession` (Ozon, Авито), `playwright.async_api` (Яндекс Маркет, fallback Ozon).
5. **Имена файлов** — `1.webp`, `2.webp`… (WB), остальные — расширение по URL/Content-Type (`jpg`/`webp`).
6. **Прогресс** — `rich Progress` с задачей на каждый артикул/фото.
7. **Обработка 403/429** — вывод подсказки подключить `PROXY_URL = os.getenv("PROXY_URL")`.
8. **Повторный ввод** — после завершения предлагает новые артикулы или возврат в меню; `KeyboardInterrupt` — корректный выход.

## Логика по площадкам (задачи реализации)
- `WBDownloader`: `vol = nm_id // 100000`, `part = nm_id // 1000`, хост `basket-XX.wbbasket.ru` по таблице границ `vol` с фоллбэком перебора хостов; цикл `1.webp`…`N.webp` через `httpx` до первого `404`.
- `OzonDownloader`: `curl_cffi` (`impersonate="chrome"`) к `/api/entrypoint-api.bx/page/json/v2?url=/product/<article>/`; при челлендже — `playwright` headless с маскировкой `webdriver`; извлечение оригиналов галереи (исключая `wc50`/`wc200`, максимизация размеров URL).
- `YandexMarketDownloader`: `playwright` headless Chromium (отключение флагов автоматизации) или `curl_cffi`; URL `/card/-/<sku>`; извлечение фото из DOM / `__INITIAL_STATE__` / `data-zone-data`, максимальное разрешение.
- `AvitoDownloader`: `curl_cffi` с ротацией `impersonate` (`chrome124`, `safari17_0`, …); HTML `https://avito.ru<id>`; полноразмерные фото (`1280x960`) из JSON в `<script>` / атрибутах галереи.

## Зависимости и команда установки (выполняет реализующий агент)
```powershell
# из корня проекта C:\Users\gabdr\projects\tzo
pip install httpx rich curl_cffi playwright
playwright install chromium
```
(`httpx` уже в dev-зависимостях `pyproject.toml`; остальные — новые.)

## Порядок задач (реализующий агент)
1. Создать `backend/scripts/download_photos.py` по порядку: импорты/константы → `BasePhotoDownloader` → `WBDownloader` → `OzonDownloader` → `YandexMarketDownloader` → `AvitoDownloader` → `main()`/точка входа.
2. Не использовать `# TODO`, `pass` и `# логика аналогична` — файл должен быть сразу запускаемым.
3. Проверить `python scripts/download_photos.py` — импортируется без ошибок, меню отображается (запуск без ввода и `Ctrl+C` для проверки обработки прерывания).
4. Прогнать линтер/типчечер (если есть в окружении) и импорт модуля (`python -c "import scripts.download_photos"` из `backend`).

## Риски и меры
- **Хрупкость селекторов**: HTML/JSON-структура маркетплейсов меняется без предупреждения; селекторы WB (хост/таблица `vol`), Ozon (внутренний API), Яндекс (`__INITIAL_STATE__`), Авито (JSON в `<script>`) могут устареть. Мера: реализовать извлечение как best-effort с несколькими фоллбэками и чёткими сообщениями об ошибке; при сбое выводить подсказку обновить селекторы. Помечено как.out-of-scope для данного плана (не требует участия пользователя).
- **Антибот/блокировки IP**: 403/429 — выводить подсказку `PROXY_URL`.
- **Playwright браузер**: обязателен `playwright install chromium`.

## Валидация (критерии готовности)
- Файл создаётся только по пути `backend/scripts/download_photos.py`.
- `python -c "import scripts.download_photos"` (из `backend`) — без `ImportError`.
- `python scripts/download_photos.py` показывает меню 1–4 и 0; `Ctrl+C` завершает процесс без трассировки.
- В ответе приведена единственная команда `pip install ...` + `playwright install chromium`.

## Открытые вопросы
Нет — спецификация пользователя полностью определена; не требуется уточнять у пользователя.

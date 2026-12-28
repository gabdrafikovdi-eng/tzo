# План: схема детального просмотра объявления и исправление response.py

## Цель
Устранить «кашу» в `schemas/response.py`, исправить баг самонаследования `ListingPublicResponse`, добавить отдельную модель для ручки перехода в объявление (`GET /listings/{listing_id}`) и привести нейминг к единой конвенции.

## Текущее состояние (контекст)
- `backend/app/modules/listings/schemas/response.py:60` — `class ListingPublicResponse(ListingPublicResponse):` самонаследуется от уже объявленного себя, получается пустой класс, который перезаписывает предыдущее определение (строки 38–48). Имя `ListingPublicResponse` больше не содержит полей `title`/`price`/… .
- `router.py` есть `POST`, `PATCH`, `GET /me`, `GET /` (публичный список), но нет `GET /{listing_id}` — ручки «открыть объявление».
- `service/listing_service.py` нет метода детального просмотра; `repository/listing_repo.py:get_listing(listing_id)` уже есть.
- `ListingResponse` сейчас используется и для создания/обновления, и как деталь владельца — смешение ролей.

## Решения по дизайну

### 1. Нейминг и иерархия схем (response.py)
| Класс | Назначение | Поля |
|---|---|---|
| `ListingBase` | Общие поля объявления | `id`, `seller_id`, `title`, `price`, `discount_price` (опц.), `discount_percent` |
| `ListingItem(ListingBase)` | Элемент списка владельца | `ListingBase` + `status` |
| `ListingDetail(ListingItem)` | Полная карточка (создать/обновить/деталь владельца) | `ListingItem` + `description`, `telegram_link`, `max_link`, `deal_terms`, `article_public` |
| `ListingPublicItem(ListingBase)` | Элемент публичного списка | `ListingBase` |
| `ListingPublicDetail(ListingPublicItem)` | Объявление при переходе (публичный деталь) | `ListingPublicItem` + `description`, `telegram_link`, `max_link`, `deal_terms`, `article_public` |
| `ListingListResponse` | Пагинированный список владельца | `items: list[ListingItem]`, `total`, `limit`, `offset` |
| `ListingPublicListResponse` | Пагинированный публичный список | `items: list[ListingPublicItem]`, `total`, `limit`, `offset` |

Удалить `ListingResponse` и битый `ListingPublicResponse` (стр. 60–61), обновить все импорты и ссылки в `router.py` и `listing_service.py`.

### 2. discount_price
Сделать опциональным (`Decimal | None`, default=None). Сейчас обязательно `gt=0`, но `discount_percent=100.00` означает «без скидки» — логически несоответствует. При отсутствии скидки `discount_price = None`.

### 3. Ручка перехода в объявление
Добавить в `router.py`:
```python
@router.get(path="/{listing_id}", response_model=ListingPublicDetail, status_code=200)
async def get_listing(listing_id: UUID, service) -> ListingPublicDetail:
```
Регистрировать ПОСЛЕ `GET /me`, чтобы `/me` не popsкак `{listing_id}="me"`.
Доступ: публичный (без авторизации), 404 если не найдено. Контроль доступа к статусу (только active) — открытый вопрос, см. ниже.

### 4. Сервис
Добавить `ListingService.get_listing_by_id(listing_id) -> ListingPublicDetail`, используя `repo.get_listing`, маппинг через `ListingPublicDetail.model_validate`.

### 5. Тесты
Добавить в `tests/test_listings_http.py`: `test_get_listing_detail_200`, `test_get_listing_not_found_404`.

## Файлы к изменению
1. `backend/app/modules/listings/schemas/response.py` — рефакторинг схем + удаление битого класса.
2. `backend/app/modules/listings/api/router.py` — импорты + новая ручка `GET /{listing_id}`.
3. `backend/app/modules/listings/service/listing_service.py` — метод `get_listing_by_id` + импорты.
4. `backend/app/modules/listings/tests/test_listings_http.py` — тесты детального просмотра.

## Порядок задач
1. Переписать `response.py` по таблице выше (убрать `ListingResponse`, битый `ListingPublicResponse`, добавить `Base/Item/Detail/Public*`).
2. Обновить импорты и response_model в `router.py`, добавить `GET /{listing_id}` после `GET /me`.
3. Обновить `listing_service.py`: заменить использование `ListingResponse`/`ListingPublicResponse` на новые имена, добавить `get_listing_by_id`.
4. Добавить тесты в `test_listings_http.py`.
5. Прогнать линтер/типче커 и тесты модуля listings.

## Валидация
- `python -m compileall` / импорт модуля без ошибок.
- Запуск `pytest backend/tests/test_listings_http.py` — зелёный.
- Отсутствие самоссылающегося определения класса (стр. 60 удалена).

## Открытые вопросы (решать перед реализацией или оставить как есть)
1. Публичный vs владельческий доступ к `GET /{listing_id}` — план предполагает публичный просмотр любого объявления; если нужно только для владельца, добавить `current_user` и проверку `seller_id`, модель `ListingDetail`.
2. Фильтрация по статусу `active` при открытии объявления — план не фильтрует (вернёт 404 только если нет записи); уточнить, должны ли `draft`/`archived` быть доступны по прямой ссылке.

## Риски
- Переименование `ListingResponse` ломает все импорты — нужно обновить `router.py` и `listing_service.py` полностью; иначе `NameError` при импорте.
- Порядок регистрации маршрутов: `/{listing_id}`必须 идти после `/me`, иначе `/me` может не совпадать.

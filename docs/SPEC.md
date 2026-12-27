# TZO — SPEC

## 1. Общие правила

- Пользователь в системе один: `User`.
- Покупатель — любой активный пользователь.
- Продавец — пользователь, создавший запись в `sellers`.
- Пока связь `User` и `Seller` — 1-к-1.
- Кабинет продавца может быть:
  - `active`;
  - `blocked`;
  - `inactive`.
- Создавать объявления может только продавец со статусом `active`.
- Объявление может редактировать только владелец кабинета.
- Сделку и её файлы могут видеть только участники сделки:
  - покупатель;
  - владелец продавца.

---

## 2. Условия объявления

Условия хранятся в `Listing.deal_terms`.

При создании сделки условия копируются в `Deal.terms_snapshot`.

После создания сделки изменение `Listing.deal_terms` не влияет на уже созданную сделку.

### Поля `deal_terms`

```json
{
  "marketplace": "wb | ozon | other",
  "search_query": "куртка мужская осенняя",
  "product_image_url": "https://...",
  "product_url": "https://...",
  "behavior_instructions": "Посмотреть фото, прочитать отзывы, при необходимости зайти к конкурентам",
  "prepayment_required": true,
  "cart_hold_hours": 2,
  "require_search_screenshot": true,
  "require_cart_screenshot": true,
  "require_pickup_receipt": false,
  "review_mode": "none | buyer_draft_approval | seller_provided_text",
  "review_text": null,
  "payout_condition": "after_published | even_if_hidden",
  "cashback_amount": "500.00",
  "currency": "RUB"
}
```

### Пояснения

- `marketplace` — площадка, где выполняется задание.
- `search_query` — поисковый запрос.
- `product_image_url` — картинка нужной карточки.
- `product_url` — прямая ссылка на карточку, если продавец хочет её дать.
- `behavior_instructions` — свободный текст с дополнительными требованиями: листать фото, читать отзывы, заходить к конкурентам и т.п.
- `prepayment_required` — нужно ли сразу оплачивать заказ на маркетплейсе.
- `cart_hold_hours` — сколько часов товар должен полежать в корзине.
- `require_search_screenshot` — нужен ли скриншот страницы поиска.
- `require_cart_screenshot` — нужен ли скриншот корзины.
- `require_pickup_receipt` — нужен ли скриншот/чек выкупа из ПВЗ.
- `review_mode` — режим работы с отзывом.
- `review_text` — текст отзыва, если продавец даёт его сам.
- `payout_condition` — условие выплаты:
  - `after_published` — выплата только после публикации отзыва;
  - `even_if_hidden` — выплата даже если маркетплейс скрыл отзыв.
- `cashback_amount` — сумма, которую продавец переводит покупателю.
- `currency` — валюта.

---

## 3. Основные сущности

### `users`

Нужно добавить:

```text
payout_details JSONB nullable
```

Пример:

```json
{
  "bank_name": "Сбер",
  "phone": "+7...",
  "account_number": "..."
}
```

Правила:

- пользователь может редактировать свои реквизиты;
- реквизиты не должны попадать в логи;
- реквизиты нельзя показывать другим пользователям вне сделки.

---

### `sellers`

Текущие статусы оставляем:

```text
active
blocked
inactive
```

Поля:

```text
id
owner_user_id unique
status
brand_name
description
created_at
updated_at
```

---

### `listings`

Нужно добавить поля квот:

```text
total_quota int default 1
reserved_count int default 0
completed_count int default 0
```

Значения:

- `total_quota` — сколько всего выкупов разрешено по объявлению.
- `reserved_count` — сколько сделок сейчас зарезервировано.
- `completed_count` — сколько сделок уже завершено.

Формула доступных слотов:

```text
available_quota = total_quota - reserved_count - completed_count
```

---

### `deals`

Поля:

```text
id UUID PK
listing_id FK
seller_id FK
buyer_user_id FK
status enum
terms_snapshot JSONB
payout_details_snapshot JSONB nullable
pending_expires_at timestamp
approved_at timestamp
order_expires_at timestamp
ordered_at timestamp
review_submitted_at timestamp
payout_pending_at timestamp
payout_sent_at timestamp
auto_complete_at timestamp
completed_at timestamp
disputed_at timestamp
cancel_reason text nullable
created_at
updated_at
```

---

### `deal_proofs`

Поля:

```text
id UUID PK
deal_id FK
author_user_id FK
kind enum
status enum
text nullable
file_key nullable
created_at
```

Типы `kind`:

```text
search_screen
cart_screen
order_screen
pickup_receipt
review_draft
review_screen
payout_screen
other
```

Статусы `status`:

```text
submitted
approved
rejected
```

Правила:

- файлы хранятся через `file_key`, а не через публичный URL;
- скачивание доступно только участникам сделки;
- для черновика отзыва используется `kind = review_draft`;
- продавец может одобрить или отклонить `review_draft`.

---

### `deal_messages`

Поля:

```text
id UUID PK
deal_id FK
author_user_id FK
text text
created_at
```

Правила:

- сообщение всегда привязано к сделке;
- писать могут только участники сделки;
- длина сообщения — ограничить, например 2000 символов;
- файлы в чате не поддерживаются в MVP;
- файлы передаются только через `deal_proofs`.

---

## 4. Машина состояний сделки

### Статусы `Deal.status`

```text
pending
approved
ordered
review_submitted
payout_pending
payout_sent
completed
rejected
cancelled
expired
disputed
```

### Переходы

```text
pending -> approved
pending -> rejected
pending -> cancelled
pending -> expired

approved -> ordered
approved -> cancelled
approved -> expired

ordered -> review_submitted
ordered -> disputed

review_submitted -> payout_pending
review_submitted -> disputed

payout_pending -> payout_sent
payout_pending -> disputed

payout_sent -> completed
payout_sent -> disputed
```

Финальные статусы:

```text
completed
rejected
cancelled
expired
disputed
```

---

## 5. Значения статусов

### `pending`

Покупатель откликнулся на объявление.

Продавец может:
- одобрить;
- отклонить.

Покупатель может:
- отменить заявку.

Таймер:

```text
12 часов
```

Если продавец не ответил за 12 часов, заявка становится `expired`.

---

### `approved`

Продавец одобрил заявку.

В этот момент:
- создаётся снимок условий сделки;
- резервируется квота объявления;
- у покупателя появляется 24 часа на оформление заказа.

Покупатель может:
- загрузить подтверждения и перевести сделку в `ordered`;
- отменить сделку.

Продавец может:
- отменить сделку, если покупатель не выходит на связь.

Если за 24 часа покупатель не перевёл сделку в `ordered`, она становится `expired`.

---

### `ordered`

Покупатель оформил заказ на маркетплейсе и загрузил обязательные подтверждения.

После этого простая отмена запрещена.

Дальше движение возможно:
- в `review_submitted`;
- в `disputed`.

---

### `review_submitted`

Покупатель подтвердил, что выкупил товар и оставил отзыв.

Продавец может:
- подтвердить выполнение условий и перевести сделку в `payout_pending`;
- открыть спор.

---

### `payout_pending`

Продавец подтвердил выполнение условий.

С этого момента продавец видит реквизиты покупателя.

Продавец должен перевести деньги напрямую.

Покупатель может открыть спор, если продавец не платит или нарушает условия.

---

### `payout_sent`

Продавец нажал «Оплатил».

В этот момент устанавливается:

```text
auto_complete_at = now + 24 hours
```

Покупатель может:
- нажать «Деньги получил» → `completed`;
- нажать «Деньги не пришли» → `disputed`.

Если покупатель ничего не сделал и прошло 24 часа, сделка автоматически становится `completed`.

---

### `completed`

Сделка успешно завершена.

---

### `rejected`

Продавец отклонил заявку на этапе `pending`.

---

### `cancelled`

Сделка отменена покупателем или продавцом до этапа `ordered`.

---

### `expired`

Сделка автоматически истекла по таймеру:
- продавец не ответил на `pending`;
- покупатель не оформил заказ после `approved`.

---

### `disputed`

Спор.

Для MVP спор является финальным статусом без админского арбитража.

Арбитраж, переоткрытие спора и ручная разблокировка — в бэклог.

---

## 6. Таймеры

### Таймер 1. Ответ продавца

Поле:

```text
pending_expires_at
```

Устанавливается при создании сделки:

```text
pending_expires_at = now + 12 hours
```

Если продавец не одобрил заявку до этого времени:

```text
pending -> expired
```

---

### Таймер 2. Оформление заказа

Поле:

```text
order_expires_at
```

Устанавливается при одобрении:

```text
order_expires_at = now + 24 hours
```

Если покупатель не перевёл сделку в `ordered`:

```text
approved -> expired
```

При этом квота объявления освобождается.

---

### Таймер 3. Автозакрытие после оплаты

Поле:

```text
auto_complete_at
```

Устанавливается при переходе в `payout_sent`:

```text
auto_complete_at = now + 24 hours
```

Автозакрытие должно быть атомарным.

Пример условия:

```sql
UPDATE deals
SET status = 'completed'
WHERE id = :deal_id
  AND status = 'payout_sent'
  AND auto_complete_at <= now();
```

Если покупатель успел открыть спор, автозакрытие не должно перезаписать `disputed`.

---

## 7. Квоты объявлений

При одобрении сделки:

1. Заблокировать строку объявления через `SELECT ... FOR UPDATE`.
2. Проверить:

```text
available_quota = total_quota - reserved_count - completed_count
available_quota > 0
```

3. Если слот есть:

```text
reserved_count += 1
```

4. Перевести сделку в `approved`.

Если сделка отменена или истекла до `ordered`:

```text
reserved_count -= 1
```

Если сделка стала `completed`:

```text
reserved_count -= 1
completed_count += 1
```

Если сделка ушла в `disputed`:

Для MVP квоту не освобождаем автоматически.

Разбор квот при спорах — в бэклог.

---

## 8. Антидубли сделок

Один покупатель не может иметь несколько активных сделок по одному объявлению.

Нужен частичный уникальный индекс:

```sql
CREATE UNIQUE INDEX uq_deals_active_listing_buyer
ON deals (listing_id, buyer_user_id)
WHERE status NOT IN ('rejected', 'cancelled', 'expired', 'completed');
```

Активными считаются:

```text
pending
approved
ordered
review_submitted
payout_pending
payout_sent
disputed
```

---

## 9. Обязательные подтверждения для переходов

### Переход `approved -> ordered`

Всегда требуется:

```text
order_screen
```

Если `require_search_screenshot = true`, также требуется:

```text
search_screen
```

Если `require_cart_screenshot = true`, также требуется:

```text
cart_screen
```

---

### Переход `ordered -> review_submitted`

Всегда требуется:

```text
review_screen
```

Если `require_pickup_receipt = true`, также требуется:

```text
pickup_receipt
```

Если `review_mode = buyer_draft_approval`, дополнительно требуется:

```text
review_draft со статусом approved
```

Если `review_mode = seller_provided_text`, продавец заранее указывает текст в `review_text`.

Если `review_mode = none`, покупатель оставляет отзыв без согласования текста.

---

### Переход `review_submitted -> payout_pending`

Разрешён только если покупатель заполнил реквизиты для выплаты.

Если реквизитов нет:

```text
400 payout_details_required
```

При переходе реквизиты покупателя фиксируются в:

```text
Deal.payout_details_snapshot
```

---

### Переход `payout_pending -> payout_sent`

Продавец нажимает «Оплатил».

Желательно приложить:

```text
payout_screen
```

Но для MVP можно сделать необязательным.

После этого реквизиты покупателя блокируются от изменения.

---

## 10. Реквизиты покупателя

Правила:

1. Покупатель может заполнить реквизиты в профиле.
2. Покупатель может указать или обновить реквизиты внутри сделки до `payout_sent`.
3. Продавец видит реквизиты только начиная с `payout_pending`.
4. После `payout_sent` реквизиты в сделке менять нельзя.
5. В логах реквизиты не хранить.

---

## 11. Файлы и хранилище

Для MVP не обязательно сразу делать S3.

Нужно сделать интерфейс:

```text
Storage
```

Пример методов:

```text
save(file) -> file_key
get_url_or_path(file_key)
delete(file_key)
```

Стартовая реализация:

```text
Локальная папка / volume
```

Позже можно заменить на:

```text
S3 / MinIO / Selectel / Yandex Object Storage
```

Правила:

- принимать только изображения:
  - `image/jpeg`;
  - `image/png`;
  - `image/webp`;
- лимит размера, например 10 МБ;
- файл отдавать только через защищённый роут;
- проверять, что пользователь является участником сделки.

---

## 12. Чат внутри сделки

Чат существует только внутри сделки.

Отдельного глобального чата нет.

Чат до сделки не реализуется.

---

### Таблица чата

Используется:

```text
deal_messages
```

Каждое сообщение привязано к:

```text
deal_id
```

---

### REST-история

Нужен эндпоинт:

```http
GET /deals/{deal_id}/messages
```

Пример параметров:

```text
limit
before_id
```

Ответ:

```json
[
  {
    "id": "uuid",
    "deal_id": "uuid",
    "author_user_id": "uuid",
    "text": "Привет",
    "created_at": "2026-12-27T12:00:00Z"
  }
]
```

Доступ:

```text
только участники сделки
```

---

### WebSocket

Путь:

```text
/ws/deals/{deal_id}/chat
```

Авторизация:

- через access token;
- для MVP допустимо передавать токен в query-параметре;
- в продакшене лучше заменить на короткий одноразовый WS-ticket или cookie-механизм.

Пример:

```text
/ws/deals/{deal_id}/chat?access_token=...
```

Перед принятием соединения сервер обязан проверить:

1. токен валиден;
2. пользователь существует;
3. сделка существует;
4. пользователь является участником сделки.

Если проверка не прошла:

```text
close connection
```

---

### Сообщение от клиента

Формат:

```json
{
  "type": "message",
  "text": "Привет, скрин заказа отправил"
}
```

Сервер:

1. проверяет текст;
2. сохраняет сообщение в `deal_messages`;
3. рассылает его всем подключённым участникам сделки.

---

### Сообщение от сервера

Формат:

```json
{
  "type": "message",
  "id": "uuid",
  "deal_id": "uuid",
  "author_user_id": "uuid",
  "text": "Привет, скрин заказа отправил",
  "created_at": "2026-12-27T12:00:00Z"
}
```

---

### Ограничения чата

Для MVP не делаем:

- вложения;
- статусы прочитано;
- печатает;
- счётчики непрочитанных;
- редактирование сообщений;
- удаление сообщений;
- глобальный чат;
- чат вне сделки.

---

## 13. Ошибки

Использовать общий формат:

```json
{
  "error_code": "deal_not_found",
  "message": "Deal not found",
  "details": {}
}
```

Примеры кодов:

```text
unauthorized
forbidden
seller_not_found
listing_not_found
deal_not_found
deal_transition_forbidden
duplicate_active_deal
quota_exhausted
payout_details_required
proof_required
file_type_invalid
file_too_large
chat_access_denied
message_too_long
```

---

## 14. Что нельзя менять без согласования

- статусы сделки;
- переходы сделки;
- логику квот;
- правила видимости реквизитов;
- правила доступа к файлам;
- модель чата.
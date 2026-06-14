# FitTrack API — Трекер тренировок

REST API для мобильного приложения **FitTrack**, реализованный на Django REST
Framework с токенной аутентификацией, кастомными permissions и автоматической
документацией Swagger / OpenAPI (drf-spectacular).

---

## Шаг 0: Концепция

**Название и слоган:** «FitTrack — твой личный журнал тренировок и прогресса»

**Предметная область:** Трекер тренировок

**Главная модель:** `Workout`

| Поле | Тип Django | Ограничения | Описание |
|---|---|---|---|
| `id` | AutoField (PK) | первичный ключ | идентификатор |
| `owner` | ForeignKey(User) | on_delete=CASCADE, related_name='workouts' | владелец тренировки |
| `type` | CharField(max_length=10, choices) | default='other' | тип тренировки (cardio, strength, yoga, swimming, cycling, walking, other) |
| `duration_min` | PositiveIntegerField | > 0, ≤ 600 (валидация) | длительность в минутах |
| `calories` | PositiveIntegerField | default=0, 0–5000 (валидация) | потраченные калории |
| `date` | DateField | обязательное | дата тренировки |
| `notes` | TextField | blank=True | заметки |
| `is_completed` | BooleanField | default=True | завершена ли тренировка |
| `created_at` | DateTimeField | auto_now_add=True | дата создания записи |
| `updated_at` | DateTimeField | auto_now=True | дата последнего изменения |

**Особая бизнес-логика:**
1. `GET /api/workouts/weekly_summary/` — суммарные калории и время тренировок
   за последние 7 дней + распределение по типам тренировок (количество,
   суммарное время и калории на каждый тип).
2. `GET /api/workouts/stats/` — общая статистика: распределение по типам,
   средняя длительность/калории, количество завершённых/незавершённых тренировок.

**Тестовый пользователь:** `alice` / `securePass123`, второй пользователь
для проверки изоляции: `bob` / `securePass456`.

**Примеры тестовых объектов (для alice):**

```json
{"type": "cardio",   "duration_min": 30, "calories": 250, "date": "2026-06-14", "notes": "Утренняя пробежка в парке", "is_completed": true}
{"type": "strength", "duration_min": 45, "calories": 300, "date": "2026-06-13", "notes": "Тренировка ног",            "is_completed": true}
{"type": "yoga",     "duration_min": 20, "calories": 80,  "date": "2026-06-12", "notes": "Вечерняя йога",             "is_completed": false}
```

---

## Таблица всех эндпоинтов

| Метод | URL | Авторизация | Тело запроса | Ответ |
|---|---|---|---|---|
| POST | `/api/auth/register/` | Нет (AllowAny) | `username, email, password, password2` | 201: `message, token, user_id, username` |
| POST | `/api/auth/token/` | Нет | `username, password` | 200: `{token}` |
| GET | `/api/workouts/` | Token required | — | 200: список своих тренировок (пагинация) |
| POST | `/api/workouts/` | Token required | `type, duration_min, calories, date, notes, is_completed` | 201: созданный объект |
| GET | `/api/workouts/{id}/` | Token + IsOwner | — | 200: детали тренировки |
| PUT | `/api/workouts/{id}/` | Token + IsOwner | все поля модели | 200: обновлённый объект |
| PATCH | `/api/workouts/{id}/` | Token + IsOwner | изменяемые поля | 200: частично обновлённый объект |
| DELETE | `/api/workouts/{id}/` | Token + IsOwner | — | 204: No Content |
| GET | `/api/workouts/?type=cardio` | Token required | — | 200: отфильтрованный список |
| GET | `/api/workouts/weekly_summary/` | Token required | — | 200: статистика за неделю (бизнес-логика) |
| GET | `/api/workouts/stats/` | Token required | — | 200: общая статистика (бизнес-логика) |

Дополнительно: `/admin/` — Django Admin, `/api/docs/` — Swagger UI,
`/api/redoc/` — ReDoc, `/api/schema/` — OpenAPI-схема.

---

## Часть 1: Модель и сериализаторы

### Диаграмма сериализаторов

```
┌─────────────────────────────┐      ┌──────────────────────────────────┐
│  WorkoutListSerializer        │      │  WorkoutDetailSerializer           │
│  (GET /workouts/  - список)   │      │  (GET/POST/PUT/PATCH детали)        │
├─────────────────────────────┤      ├──────────────────────────────────┤
│ Поля:                          │      │ Поля: '__all__'                    │
│  id, type, type_display,       │      │  id, owner, type, type_display,    │
│  duration_min, calories,       │      │  duration_min, calories, date,     │
│  date, is_completed,           │      │  notes, is_completed,              │
│  owner_username                │      │  created_at, updated_at,           │
│                                 │      │  owner_username                    │
│ read_only:                     │      │ read_only:                         │
│  id, owner_username,           │      │  id, owner, created_at,            │
│  type_display                  │      │  updated_at, owner_username,       │
│                                 │      │  type_display                      │
│ Валидация: нет                 │      │ Валидация:                         │
│                                 │      │  validate_duration_min() —         │
│                                 │      │   0 < duration_min ≤ 600           │
│                                 │      │  validate_calories() —             │
│                                 │      │   0 ≤ calories ≤ 5000              │
└─────────────────────────────┘      └──────────────────────────────────┘

┌──────────────────────────────────┐
│  RegisterSerializer (ModelSerializer  │
│  на основе User)                       │
├──────────────────────────────────┤
│ Вход: username, email,                 │
│        password, password2             │
│ password / password2 — write_only     │
│ Валидация: password == password2       │
│ create(): create_user(), убирает       │
│   password2 из validated_data           │
│ Выход (во ViewSet): message, token,     │
│   user_id, username                     │
└──────────────────────────────────┘
```

### Письменный ответ — что такое сериализатор

**Сериализатор в DRF** — это компонент, который преобразует сложные объекты
Python (модели Django, querysets) в форматы, удобные для передачи по сети
(JSON, XML), и выполняет обратное преобразование — десериализацию входящих
данных в объекты Python с одновременной валидацией.

**ModelSerializer vs Serializer:** `Serializer` требует явного описания
каждого поля и методов `create()`/`update()`. `ModelSerializer` —
надстройка, которая автоматически генерирует поля на основе указанной модели
(`Meta.model`), создаёт стандартные реализации `create()`/`update()` и
валидаторы на основе ограничений модели (`max_length`, `unique` и т.д.),
что значительно сокращает объём кода.

**Зачем два сериализатора (List и Detail):** список (`WorkoutListSerializer`)
возвращает только ключевые поля — это уменьшает объём передаваемых данных и
ускоряет ответ при выводе множества объектов (например, в мобильном
приложении на экране списка тренировок не нужны `notes` и `updated_at`).
Детальный (`WorkoutDetailSerializer`) возвращает полную информацию об объекте
и используется для создания/редактирования, где требуется доступ ко всем
полям и кастомная валидация (`validate_duration_min`, `validate_calories`).

---

## Часть 2: Аутентификация и тестирование

### Письменный ответ — TokenAuthentication

**TokenAuthentication** — схема аутентификации DRF, при которой каждому
пользователю присваивается уникальный токен (случайная строка), хранящийся в
таблице `authtoken.Token`. Токен передаётся клиентом в заголовке HTTP-запроса:

```
Authorization: Token 9a8b7c6d5e4f3a2b1c...
```

При получении запроса DRF ищет токен в базе и, если он найден, аутентифицирует
соответствующего пользователя.

**Отличия:**
- **От сессионной аутентификации:** сессии хранят состояние на сервере
  (session ID в cookie), требуют CSRF-защиты и плохо подходят для мобильных
  клиентов без поддержки cookies. Токен — самодостаточная учётная единица,
  не требует cookies и CSRF, что удобно для мобильных приложений и SPA.
- **От Basic Auth:** Basic Auth передаёт логин и пароль (в Base64) при каждом
  запросе, что требует хранения пароля на клиенте и небезопасно без HTTPS.
  Токен — это не пароль, его можно отозвать без смены пароля пользователя.

### Письменный ответ — has_permission() vs has_object_permission()

- **`has_permission(request, view)`** — вызывается **первым**, на уровне
  всего запроса/view, **до** получения конкретного объекта. Определяет,
  имеет ли пользователь право в принципе обращаться к данному эндпоинту
  (например, `IsAuthenticated` проверяет, что пользователь вошёл в систему).
  Используется для списков (`GET /workouts/`) и создания (`POST /workouts/`),
  где объекта ещё нет.

- **`has_object_permission(request, view, obj)`** — вызывается **вторым**,
  только для action-ов, работающих с конкретным объектом (`retrieve`,
  `update`, `partial_update`, `destroy`), **после** того как `get_object()`
  получил объект из `get_queryset()`. В проекте `IsOwner.has_object_permission`
  проверяет `obj.owner == request.user`.

**Порядок вызова:** сначала `has_permission()` для всего класса
permission, затем (если объект запрашивается) — `has_object_permission()`.
Оба нужны, потому что некоторые проверки (аутентифицирован ли пользователь)
не зависят от объекта, а другие (является ли пользователь владельцем) —
зависят. Без `has_object_permission` любой аутентифицированный пользователь
мог бы получить доступ к чужому объекту по его ID.

### Результаты 12 тест-кейсов

| № | Сценарий | HTTP-метод + URL | Ожидаемый код | Фактический код | Статус |
|---|---|---|---|---|---|
| 1 | Регистрация (валидные данные) | POST `/api/auth/register/` | 201 | 201 | PASS |
| 2 | Регистрация (пароли не совпадают) | POST `/api/auth/register/` | 400 | 400 | PASS |
| 3 | Получение токена (верный пароль) | POST `/api/auth/token/` | 200 | 200 | PASS |
| 4 | GET список без токена | GET `/api/workouts/` | 401 | 401 | PASS |
| 5 | Создать объект (POST) | POST `/api/workouts/` | 201 | 201 | PASS |
| 6 | Получить список (GET) | GET `/api/workouts/` | 200 | 200 | PASS |
| 7 | Частичное обновление (PATCH) | PATCH `/api/workouts/1/` | 200 | 200 | PASS |
| 8 | Удаление своего объекта (DELETE) | DELETE `/api/workouts/3/` | 204 | 204 | PASS |
| 9 | Доступ к чужому объекту | GET `/api/workouts/1/` (от bob) | 404 | 404 | PASS |
| 10 | Статистика (кастомный action) | GET `/api/workouts/weekly_summary/`, `/stats/` | 200 | 200 | PASS |
| 11 | Фильтрация по полю | GET `/api/workouts/?type=strength` | 200 | 200 | PASS |
| 12 | POST с невалидными данными | POST `/api/workouts/` (duration_min=-5) | 400 | 400 | PASS |

Все ответы зафиксированы в `docs/test_results.json` (вывод реальных запросов,
выполненных к запущенному серверу).

---

## Часть 3: Финальная таблица функциональности

| № | Функция | Реализовано в | Технология | Статус |
|---|---|---|---|---|
| 1 | Регистрация пользователя | `RegisterView` | `CreateAPIView` | ✅ |
| 2 | Получение токена | `obtain_auth_token` | `TokenAuthentication` | ✅ |
| 3 | CRUD главной модели | `WorkoutViewSet` | `ModelViewSet` | ✅ |
| 4 | Изоляция по владельцу | `get_queryset()` | `filter(owner=user)` | ✅ |
| 5 | IsOwner permission | `permissions.py` | `BasePermission` | ✅ |
| 6 | Валидация данных | `serializers.py` | `validate_duration_min`, `validate_calories` | ✅ |
| 7 | Фильтрация (query-params) | `get_queryset()` | `request.query_params` | ✅ |
| 8 | Кастомные `@action` | `views.py` | `weekly_summary`, `stats` + ORM aggregate | ✅ |
| 9 | Swagger UI документация | `urls.py` + `@extend_schema` | drf-spectacular | ✅ |
| 10 | Пагинация | `settings.py` | `PageNumberPagination` | ✅ |

---

## Часть 3: Итоговые вопросы

### 11. Жизненный цикл запроса в DRF

1. **Аутентификация** — `TokenAuthentication` извлекает токен из заголовка
   `Authorization: Token ...`, находит пользователя и устанавливает
   `request.user`.
2. **Permissions** — DRF вызывает `has_permission()` для каждого класса в
   `permission_classes` (`IsAuthenticated`, `IsOwner`). Для action-ов с
   конкретным объектом дополнительно вызывается `has_object_permission()`.
3. **Сериализатор** — для входящих данных (`POST`/`PUT`/`PATCH`) создаётся
   `WorkoutDetailSerializer(data=request.data)`.
4. **Валидация** — `serializer.is_valid()` запускает встроенные валидаторы
   полей модели, а также кастомные `validate_<field>()` (например,
   `validate_duration_min`).
5. **Сохранение** — при успешной валидации вызывается `serializer.save()`,
   что приводит к `perform_create()` или `perform_update()`; в
   `WorkoutViewSet.perform_create()` дополнительно устанавливается
   `owner=request.user`.
6. **Ответ** — DRF сериализует сохранённый объект обратно в JSON и
   возвращает `Response` с соответствующим HTTP-статусом (201, 200 и т.д.).

### 12. ModelViewSet и DefaultRouter

`ModelViewSet` объединяет реализацию пяти стандартных действий CRUD:
`list` (GET-список), `create` (POST), `retrieve` (GET по ID), `update`
(PUT), `partial_update` (PATCH) и `destroy` (DELETE). Все они реализованы
автоматически через стандартные generic-механизмы DRF на основе
`queryset` и `serializer_class` (в данном проекте — через
`get_queryset()`/`get_serializer_class()`).

`DefaultRouter` автоматически генерирует URL-маршруты для всех этих
действий на основе одной строки `router.register(r'workouts',
WorkoutViewSet, basename='workout')`: `GET/POST /workouts/`,
`GET/PUT/PATCH/DELETE /workouts/{pk}/`, а также маршруты для кастомных
`@action` (`/workouts/weekly_summary/`, `/workouts/stats/`).

`basename` используется для генерации имён URL-маршрутов (`workout-list`,
`workout-detail` и т.п.) в Django `reverse()`. Он обязателен, если у
ViewSet нет атрибута `queryset` (как в нашем случае, где queryset строится
динамически в `get_queryset()`), так как router не может вывести имя из
модели автоматически.

### 13. Почему `filter(owner=request.user)`, а не `.all()`

`get_queryset()` всегда возвращает `Workout.objects.filter(owner=self.request.user)`,
потому что иначе любой аутентифицированный пользователь получил бы доступ
ко **всем** тренировкам **всех** пользователей системы — как при просмотре
списка (`GET /workouts/`), так и при работе с конкретным объектом по ID
(`GET/PUT/PATCH/DELETE /workouts/{id}/`), поскольку `get_object()` берёт
объект именно из этого queryset.

**Пример сценария:** если убрать фильтрацию и использовать `.all()`, то
после регистрации `bob` мог бы выполнить `GET /api/workouts/1/` (запись
`alice`) и получить полные данные её тренировки — включая личные заметки
(`notes`), что является утечкой персональных данных. С фильтрацией по
`owner=request.user` запрос `bob` к `/workouts/1/` возвращает `404 Not
Found`, так как объект с `id=1` отсутствует в его собственном queryset —
именно это поведение подтверждено тест-кейсом №9.

### 14. `@extend_schema` и OpenAPI

`@extend_schema` (и `@extend_schema_view` для целых ViewSet-ов) — декоратор
drf-spectacular, позволяющий вручную дополнить автоматически сгенерированную
OpenAPI-схему: добавить человекочитаемые `summary` и `description`,
описать query-параметры (`OpenApiParameter`, например `?type=cardio`),
указать примеры запросов (`OpenApiExample`) и явно задать сериализатор
ответа (`responses={200: ...}`). Это улучшает Swagger UI: вместо
generic-названий вроде "POST /workouts/" появляются понятные описания,
примеры тела запроса и список допустимых значений enum.

**OpenAPI-спецификация** — стандартизированный (JSON/YAML) машиночитаемый
формат описания REST API: эндпоинты, методы, параметры, схемы запросов и
ответов, коды статусов. Автодокументация важна для мобильных
разработчиков, потому что: (1) позволяет генерировать клиентский код
(модели, HTTP-клиенты) автоматически; (2) даёт интерактивный Swagger UI
для тестирования эндпоинтов без написания кода; (3) служит единым
источником истины о контракте API, синхронизированным с реальным кодом
(в отличие от вручную написанной документации, которая может отставать).

### 15. REST API vs Django-сайт с HTML

Обычный Django-сайт использует `render()` и шаблоны (`templates/*.html`),
возвращая **полностью сформированные HTML-страницы**, рассчитанные на
отображение в браузере и взаимодействие через переходы по ссылкам и формы.

**REST API** (как `FitTrack`) возвращает **структурированные данные** в
формате JSON — без какого-либо представления. Клиент (мобильное приложение,
SPA) сам решает, как отобразить эти данные.

**Почему JSON предпочтителен для мобильного приложения:**
1. HTML-шаблоны привязаны к веб-браузеру и DOM; мобильное приложение (iOS/
   Android, Flutter, React Native) не использует HTML-рендеринг и не может
   эффективно "распарсить" HTML-страницу для получения данных.
2. JSON — компактный, универсальный формат, который легко десериализовать
   в нативные объекты (Swift `Codable`, Kotlin data class) и отрисовать в
   нативном UI приложения.
3. Один и тот же JSON API (`FitTrack`) может обслуживать одновременно
   мобильное приложение, веб-фронтенд (React) и сторонние интеграции —
   логика и представление полностью разделены, что соответствует принципу
   разделения ответственности (separation of concerns).

---

## Запуск проекта

```bash
pip install django djangorestframework drf-spectacular
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

- Swagger UI: http://127.0.0.1:8000/api/docs/
- ReDoc: http://127.0.0.1:8000/api/redoc/
- Django Admin: http://127.0.0.1:8000/admin/

Для авторизации в Swagger UI нажмите кнопку **Authorize** и введите
`Token <ваш_токен>`, полученный через `/api/auth/register/` или
`/api/auth/token/`.

## Структура проекта

```
myapi/
    manage.py
    db.sqlite3
    myapi/
        settings.py    ← конфигурация (DRF, drf-spectacular, INSTALLED_APPS)
        urls.py        ← главный маршрутизатор (admin, api, docs, redoc)
    core/
        models.py       ← модель Workout
        serializers.py   ← WorkoutListSerializer, WorkoutDetailSerializer, RegisterSerializer
        views.py         ← RegisterView, WorkoutViewSet (CRUD + weekly_summary + stats)
        permissions.py   ← IsOwner
        urls.py          ← маршруты /api/workouts/, /api/auth/register/
        admin.py         ← регистрация модели в админке
        migrations/      ← миграции БД
    docs/
        test_results.json ← результаты выполнения 12 тест-кейсов
```

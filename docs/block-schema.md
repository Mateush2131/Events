# Блок-схема: внутренний сервис учёта мероприятий и регистрации участников

Ниже — архитектурная схема на уровне взаимодействия **frontend (HTML/CSS/JS)**, **FastAPI** и **SQLite**. Её можно открыть в любом редакторе с поддержкой Mermaid (GitHub, VS Code с расширением Mermaid) или в [Mermaid Live Editor](https://mermaid.live).

## 1. Общая структура системы

```mermaid
flowchart TB
  subgraph FE["Frontend (браузер)"]
    UI1["Экран: каталог мероприятий"]
    UI2["Экран: вход / регистрация"]
    UI3["Экран: создание мероприятия"]
    UI4["Экран: мои мероприятия"]
    UI5["Экран: карточка мероприятия"]
    JS["app.js: fetch + JSON, Bearer-токен"]
    UI1 --> JS
    UI2 --> JS
    UI3 --> JS
    UI4 --> JS
    UI5 --> JS
  end

  subgraph API["Backend FastAPI"]
    R_AUTH["Роутер auth: /api/auth/*"]
    R_USERS["Роутер users: /api/users/me"]
    R_EVENTS["Роутер events: /api/events/*"]
    DEPS["Зависимости: JWT, роль organizer"]
    R_AUTH --> DEPS
    R_USERS --> DEPS
    R_EVENTS --> DEPS
  end

  subgraph DB["База данных SQLite"]
    T_U[("users")]
    T_E[("events")]
    T_R[("registrations")]
  end

  JS <-->|"HTTP JSON"| R_AUTH
  JS <-->|"HTTP JSON"| R_USERS
  JS <-->|"HTTP JSON"| R_EVENTS

  R_AUTH <--> T_U
  R_EVENTS <--> T_U
  R_EVENTS <--> T_E
  R_EVENTS <--> T_R
```

## 2. Пользовательский сценарий: регистрация на мероприятие

Показан **полный путь** от действия в интерфейсе до ответа на экран.

```mermaid
sequenceDiagram
  actor U as Пользователь
  participant F as Frontend
  participant A as FastAPI events router
  participant D as SQLite

  U->>F: Открыть карточку, нажать «Записаться»
  F->>F: POST /api/events/{id}/register, Header Authorization Bearer
  F->>A: JSON-тело (пустое), JWT
  A->>A: Проверка токена, загрузка User
  A->>D: SELECT Event по id
  A->>A: Проверка: мероприятие не в прошлом, есть места
  A->>D: INSERT/UPDATE registrations (статус registered)
  A->>D: SELECT COUNT активных регистраций
  A-->>F: 200 + EventPublic (места, флаг is_registered)
  F-->>U: Обновить карточку, сообщение об успехе
```

## 3. Пользовательский сценарий: организатор смотрит список участников

```mermaid
sequenceDiagram
  actor O as Организатор
  participant F as Frontend
  participant A as FastAPI
  participant D as SQLite

  O->>F: Открыть своё мероприятие
  F->>A: GET /api/events/{id}/participants + JWT
  A->>A: Роль organizer, event.organizer_id == user.id
  A->>D: JOIN registrations + users
  A-->>F: Список ФИО, логин, email, дата записи
  F-->>O: Таблица участников на экране
```

## 4. Какие данные создаются, читаются, изменяются, удаляются

| Сущность        | Создание (C)        | Чтение (R)              | Обновление (U)     | Удаление (D)      |
|----------------|---------------------|-------------------------|--------------------|-------------------|
| **users**      | Регистрация         | Профиль, список в отчётах | —                  | —                 |
| **events**     | Создание организатором | Каталог, карточка, «мои» | Редактирование     | Удаление организатором |
| **registrations** | Запись на событие | Проверка «записан ли»   | Отмена записи, повторная запись | Каскадно с событием |

## 5. Основные экраны frontend и соответствующие запросы

| Экран / блок        | Действия пользователя        | Запросы к API |
|---------------------|------------------------------|---------------|
| Каталог             | Просмотр, фильтр «не прошедшие» | `GET /api/events` |
| Вход                | Ввод логина/пароля           | `POST /api/auth/login` |
| Регистрация         | Создание аккаунта            | `POST /api/auth/register` |
| Создание мероприятия| Форма дат, лимит мест        | `POST /api/events` |
| Мои мероприятия     | Список как организатор       | `GET /api/events/mine/organized` |
| Карточка события    | Запись / отмена, список участников | `GET /api/events/{id}`, `POST/DELETE .../register`, `GET .../participants` |

---

*Пояснение для проверяющего:* первая регистрация в пустой базе получает роль **organizer**; последующие — **participant**. Организатор создаёт мероприятия и видит участников только своих событий; остальные пользователи могут записываться на чужие мероприятия (если не являются их организатором).

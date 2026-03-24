# Внутренний сервис: учёт мероприятий и регистрация участников (вариант 6)

**Задача:** автоматизировать внутренние мероприятия учебного заведения или отдела: создание событий, лимит мест, запись участников, список зарегистрированных для организатора.

**Стек:** HTML + CSS + JavaScript, FastAPI, SQLite.

**Роли:** `organizer` (первый зарегистрированный пользователь в пустой БД; создаёт и ведёт мероприятия), `participant` (остальные; записываются на мероприятия других организаторов).

## Запуск

Рабочий каталог — **`events-registration/backend`** (именно там лежит `requirements.txt` и свой `.venv`).

```bash
cd events-registration/backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Дальше сервер можно поднять любым из способов:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# или
python run.py
# или
python -m app
```

**Частые ошибки**

- **Не активируйте venv из папки «Мои проекты»** (`~/.../Мои проекты/.venv`) — там нет FastAPI. Нужен **`events-registration/backend/.venv`**.
- **Не запускайте** `python app/main.py` — файл рассчитан на импорт пакета `app` и запуск через **uvicorn**. Используйте команды выше из каталога `backend`.
- Команда **`python3 main.py`** из корня «Мои проекты» ищет несуществующий `main.py` там — сначала перейдите в **`backend`**.

Откройте в браузере: `http://127.0.0.1:8000/` — отдаётся статика из папки `frontend/`, API: `http://127.0.0.1:8000/api/`.

База данных: файл `backend/data/events.db` (создаётся при первом запуске).

## Документация API

После запуска: `http://127.0.0.1:8000/docs` (Swagger).

## Блок-схема архитектуры

См. [`docs/block-schema.md`](docs/block-schema.md).

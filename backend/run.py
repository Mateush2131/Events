"""
Запуск сервера из каталога backend (где лежит этот файл):

    cd events-registration/backend
    source .venv/bin/activate          # Windows: .venv\\Scripts\\activate
    pip install -r requirements.txt    # один раз
    python run.py

Не используйте venv из родительской папки «Мои проекты» — зависимости ставятся в backend/.venv.
"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)

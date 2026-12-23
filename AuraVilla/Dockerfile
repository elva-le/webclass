FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py init_db.py schema.sql ./
COPY templates/ templates/
COPY static/ static/
CMD ["sh", "-c", "python init_db.py --sample && exec gunicorn --bind 0.0.0.0:${PORT:-8000} app:app"]

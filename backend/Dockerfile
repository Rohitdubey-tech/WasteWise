FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 WASTEWISE_ROOT=/app
WORKDIR /app

COPY requirements.txt .
RUN grep -vE "^(matplotlib|jupyter|pytest|httpx)" requirements.txt > /tmp/req.txt \
    && pip install --no-cache-dir -r /tmp/req.txt

COPY ml ./ml
COPY backend ./backend

# Train at build time if no model was committed, so the image always serves forecasts.
RUN test -f ml/saved_models/waste_model.joblib || python -m ml.training.train

WORKDIR /app/backend
EXPOSE 8010
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8010}"]

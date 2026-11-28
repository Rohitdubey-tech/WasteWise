FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 WASTEWISE_ROOT=/app
WORKDIR /app

RUN pip install --no-cache-dir fastapi "uvicorn[standard]" sqlalchemy pydantic psycopg2-binary \
    numpy pandas scikit-learn joblib

COPY ml ./ml
COPY backend ./backend

# Train at build time if no model was committed, so the image always serves forecasts.
RUN test -f ml/saved_models/waste_model.joblib || python -m ml.training.train

WORKDIR /app/backend
EXPOSE 8010
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8010"]

FROM python:3.12.16-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home --shell /bin/bash appuser

COPY --chown=appuser:appuser app/ ./app/

USER appuser

EXPOSE 8080

# --no-access-log: the app writes its own JSON line per request. Uvicorn's
# plain-text access log would mix non-JSON lines into the same stream.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]

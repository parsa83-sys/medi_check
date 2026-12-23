FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils tesseract-ocr && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 10001 medicheck && mkdir -p /app/data && chown -R medicheck:medicheck /app
COPY --chown=medicheck:medicheck backend backend
COPY --chown=medicheck:medicheck dist dist
COPY --chown=medicheck:medicheck assets assets
COPY --chown=medicheck:medicheck ml/demo-model.json ml/demo-model.json
USER medicheck
EXPOSE 8000
CMD ["uvicorn","backend.app:app","--host","0.0.0.0","--port","8000","--proxy-headers"]

# Ambiente de desenvolvimento (testes, lint e prévia dos ícones).
# O app em si roda no Windows, porque precisa da bandeja e do G HUB do computador.
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY . .
ENV PYTHONPATH=/app/src:/app/tests
CMD ["python", "-m", "pytest", "-q"]

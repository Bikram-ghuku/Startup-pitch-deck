FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY . .
# Decks and photos are kept in /app/output: mount a volume there
RUN useradd --uid 10001 --no-create-home app && mkdir output && chown app output
USER app
VOLUME /app/output
EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=10s --start-period=90s --start-interval=3s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=8)"]
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]

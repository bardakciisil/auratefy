FROM python:3.13-slim
WORKDIR /uygulama
ENV PYTHONUNBUFFERED=1 AURATEFY_KB=/uygulama/data/kb
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
COPY data/kb ./data/kb
RUN useradd --no-create-home auratefy && mkdir /veri && chown auratefy /veri
USER auratefy
CMD ["uvicorn", "auratefy.api:app", "--host", "0.0.0.0", "--port", "8000"]

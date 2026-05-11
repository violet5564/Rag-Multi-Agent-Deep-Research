FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1
ENV CHAINLIT_HOST=0.0.0.0
ENV CHAINLIT_PORT=8000

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "python -m chainlit run chainlit_app.py --host ${CHAINLIT_HOST:-0.0.0.0} --port ${CHAINLIT_PORT:-8000} --headless"]

FROM python:3.12-slim

WORKDIR /app

COPY requirements-consumers.txt .
RUN pip install --no-cache-dir -r requirements-consumers.txt

COPY src/ ./src/

ENV PYTHONUNBUFFERED=1
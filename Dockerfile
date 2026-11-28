FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app


COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt


COPY sprint1/ ./sprint1/


RUN mkdir -p /app/dados

EXPOSE 8000

CMD ["uvicorn", "sprint1.api:app", "--host", "0.0.0.0", "--port", "8000"]
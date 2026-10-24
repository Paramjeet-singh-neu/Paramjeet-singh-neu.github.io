FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY beta/requirements.txt /app/beta/requirements.txt
RUN pip install --no-cache-dir -r /app/beta/requirements.txt

COPY beta /app/beta
COPY coachme/coach_check.py /app/coachme/coach_check.py

ENV PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    COACHME_DATA_DIR=/data \
    COACHME_REFS_DIR=/data/references

EXPOSE 8080
CMD ["gunicorn", "-w", "1", "--timeout", "120", "-b", "0.0.0.0:8080", "beta.wsgi:app"]

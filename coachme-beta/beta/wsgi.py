"""Gunicorn entrypoint: `gunicorn -w 1 -b 0.0.0.0:8080 beta.wsgi:app`."""

from beta.app import create_app

app = create_app()

# The public app on Google Cloud Run (see gcp/deploy.sh). Render doesn't use this.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 APP_MODE=public
WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py web.py ./
COPY src ./src
COPY assets ./assets
COPY gcp/cloud_run_app.py ./gcp/

# compiled ahead, so a cold start doesn't have to
RUN python -m compileall -q src gcp main.py web.py

RUN useradd --system --create-home app
USER app

# Cloud Run sets $PORT
CMD exec uvicorn gcp.cloud_run_app:app --host 0.0.0.0 --port ${PORT:-8080}

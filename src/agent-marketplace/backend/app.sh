#!/bin/bash
# S2I run-script convention: the python-311 S2I builder auto-discovers and
# execs this file at container startup (see openshift/backend-buildconfig.yaml).
#
# Uses gunicorn with the uvicorn worker class so FastAPI's async request
# handlers actually run on an event loop (gunicorn's default sync workers
# would silently block instead). `PORT` matches the container port set by
# the Helm backend Deployment (helm/templates/backend/deployment.yaml);
# `GUNICORN_WORKERS` can be tuned per deployment without rebuilding the image.
set -euo pipefail

exec gunicorn \
  -k uvicorn.workers.UvicornWorker \
  -b "0.0.0.0:${PORT:-8080}" \
  -w "${GUNICORN_WORKERS:-2}" \
  --access-logfile - \
  app.main:app

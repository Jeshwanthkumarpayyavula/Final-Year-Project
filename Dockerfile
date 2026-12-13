FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 FIELDTRIP_PUBLIC_DEMO=1
WORKDIR /app
COPY rl_trip_gpu/requirements-web.txt .
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch==2.9.1" \
    && pip install --no-cache-dir -r requirements-web.txt

COPY rl_trip_gpu/*.py ./
COPY rl_trip_gpu/static/ static/
COPY rl_trip_gpu/templates/ templates/
COPY rl_trip_gpu/datasets/ datasets/
COPY rl_trip_gpu/models/ppo_best.pt models/
RUN useradd --create-home fieldtrip && mkdir user_data && chown fieldtrip user_data
USER fieldtrip

CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 2 --timeout 120 server:app"]

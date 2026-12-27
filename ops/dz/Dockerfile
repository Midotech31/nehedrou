FROM python:3.12-slim-trixie
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install --no-install-recommends -y postgresql-client-17 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.lock ./
RUN python -m pip install --no-cache-dir --require-hashes -r requirements.lock
COPY . .
RUN python scripts/compile_messages.py && python scripts/check_translations.py \
    && python manage.py collectstatic --noinput --verbosity 0 \
    && useradd -u 10001 -m -s /usr/sbin/nologin appuser \
    && install -d -o 10001 -g 10001 -m 0700 /private /private/media
USER 10001:10001
EXPOSE 10000
CMD ["python","scripts/render_start.py"]

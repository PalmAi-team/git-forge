FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    REPO_DECK_DATA_DIR=/data \
    REPOS_ROOT_DIR=/data/repos

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 repo-deck \
    && useradd --system --uid 10001 --gid repo-deck --create-home repo-deck \
    && mkdir -p /data \
    && chown -R repo-deck:repo-deck /data

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir -r /app/requirements.txt

COPY backend /app/backend
COPY repo_deck /app/repo_deck

USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "repo_deck.hosting.server"]

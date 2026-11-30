#!/bin/sh
# Starts the API in Docker. Needs no .env: see docker-compose.yml.
set -eu

# Without a session secret of your own (unset, or still the .env.example placeholder), make a
# random one on the first start and keep it in the data volume. It is never printed.
case "${SESSION_SECRET:-}" in
  "" | replace-with*)
    if [ ! -s /data/session_secret ]; then
      (umask 077 && python -c 'import secrets; print(secrets.token_hex(32))' > /data/session_secret)
    fi
    SESSION_SECRET="$(cat /data/session_secret)"
    export SESSION_SECRET
    ;;
esac

# The two demo ASHAs and their mock babies. Babies are only made in an empty database.
if [ "${SEED_DEMO:-0}" = "1" ]; then
  python -m scripts.seed
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000

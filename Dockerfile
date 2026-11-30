# Two images, built from the repo root. `docker compose up --build` runs both.
#   web: the built app and an /api proxy (nginx, port 3000)
#   api: the backend, which can also serve the built app by itself. It is the last stage, so a
#        plain `docker build .` (and a one-container host such as Render) gives the whole app.
FROM node:24-slim AS web-build
WORKDIR /srv/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# An empty API address: the app calls /api on the address it was opened from.
RUN VITE_API_URL= npm run build

FROM nginx:1.28-alpine AS web
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=web-build /srv/frontend/dist /usr/share/nginx/html
EXPOSE 3000

FROM python:3.12-slim AS api

# For the form PDF: WeasyPrint draws text with Pango, which shapes Devanagari with HarfBuzz.
# The fonts themselves are in backend/assets/fonts, so no font package is needed.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Named folders only: .env, the database and local files are never copied into the image.
COPY backend/app app
COPY backend/assets assets
COPY backend/scripts scripts
# The form PDF and the form record read the format file from here.
COPY docs/formats /srv/docs/formats
# The built app, for when this container runs on its own.
COPY --from=web-build /srv/frontend/dist /srv/web

COPY docker/start-api.sh /srv/start-api.sh

# /data holds the database when run with docker compose.
RUN useradd --create-home api && mkdir /data && chown api /srv/backend /data
USER api

# This is a demo image: it makes the mock accounts in an empty database. SEED_DEMO=0 turns it off.
ENV SEED_DEMO=1
# No keys are built into the image; they come from the environment at run time.
EXPOSE 8000
CMD ["sh", "/srv/start-api.sh"]

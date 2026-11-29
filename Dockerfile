# The backend API only; the frontend is built and served separately.
# Build from the repo root: docker build -t swarsakhi-api .
FROM python:3.12-slim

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

RUN useradd --create-home api && chown api /srv/backend
USER api

# Give secrets when running, for example: docker run --env-file .env -p 8000:8000 swarsakhi-api
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

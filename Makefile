.PHONY: install backend frontend test seed seed-demo

install:
	python3 -m venv backend/.venv
	backend/.venv/bin/pip install -r backend/requirements.txt
	cd frontend && npm install

backend:
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

test:
	cd backend && .venv/bin/pytest -q

seed:
	cd backend && .venv/bin/python -m scripts.seed

# Adds mock babies with saved mock visits, so Records and Report are not empty. Run it only
# when you want demo data. Run `make seed` first.
seed-demo:
	cd backend && .venv/bin/python -m scripts.seed_demo

.PHONY: phone tunnel

# Phone testing. Run `make backend`, `make phone` and `make tunnel` in three terminals.
phone:
	cd frontend && npm run phone

# A public HTTPS link to `make phone`. It has no password: anyone with the link can open
# the app and log in with the demo PINs. Stop it (Ctrl+C) when you are not testing.
tunnel:
	ngrok http 127.0.0.1:4173

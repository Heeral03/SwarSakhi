.PHONY: install backend frontend test seed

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

.PHONY: phone tunnel

# Phone testing. Run `make backend`, `make phone` and `make tunnel` in three terminals.
phone:
	cd frontend && npm run phone

# A public HTTPS link to `make phone`, behind a password that is made on first use.
# Stop it (Ctrl+C) when you are not testing: each recap check uses your LLM quota.
tunnel:
	python3 backend/scripts/tunnel_policy.py
	ngrok http 127.0.0.1:4173 --traffic-policy-file .phone/policy.yml

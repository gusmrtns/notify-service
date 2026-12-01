.PHONY: run test lint typecheck demo

run:
	uvicorn notify.main:app --reload --host 0.0.0.0 --port 8000

test:
	pytest -v

lint:
	ruff check src tests

typecheck:
	mypy src

demo:
	python scripts/seed_tenants.py

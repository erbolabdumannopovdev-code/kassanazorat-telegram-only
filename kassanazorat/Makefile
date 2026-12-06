.PHONY: up dev test seed e2e audit smoke

up:
	python3 -m backend.seed
	python3 -m uvicorn backend.main:app --host 0.0.0.0 --port 8000

dev:
	python3 -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

test:
	python3 -m unittest discover -s tests -v

seed:
	python3 -m backend.seed

e2e:
	npx playwright test web/tests/web.spec.ts

audit:
	eslint --no-eslintrc --env browser,es6 --parser-options=ecmaVersion:2020,sourceType:module web/i18n.js web/api.js web/app.js web/sw.js
	@echo "Secret scan:"
	@! grep -rnE "OwnerPass123!|ManagerPass123!" backend/ web/ docs/

smoke:
	bash scripts/smoke.sh

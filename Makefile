COMPOSE = docker compose --env-file .env.secure -f compose.secure.yml

.PHONY: secure down-secure test
secure: .env.secure
	$(COMPOSE) up -d --build

down-secure: .env.secure
	$(COMPOSE) down

# Runs again when this file changes: adds the missing keys and keeps the existing ones.
.env.secure: Makefile
	@umask 077; touch $@; \
	for key in SECURE_POSTGRES_PASSWORD APP_DB_PASSWORD APP_JWT_SECRET APP_EXPORT_KEY APP_DEMO_PASSWORD; do \
		grep -q "^$$key=" $@ || echo "$$key=$$(openssl rand -hex 32)" >> $@; \
	done

test: .env.secure
	@set -e; export SECURE_TARGET=test; \
	project=fleetsec-test-$$$$; \
	trap '$(COMPOSE) -p "$$project" down -v --rmi local' EXIT; \
	$(COMPOSE) -p "$$project" run --build --rm api

.PHONY: openapi
openapi: .env.secure
	@set -eu; \
	image=$$(docker build --quiet --target test .); \
	tmp=$$(mktemp app/openapi.yaml.XXXXXX); \
	trap 'if test -f "$$tmp"; then rm "$$tmp"; fi' EXIT; \
	docker run --rm --network none --env-file .env.secure "$$image" \
		python -c 'import sys, yaml; from app.main import create_app; yaml.safe_dump(create_app().openapi(), sys.stdout, sort_keys=False, allow_unicode=True)' > "$$tmp"; \
	chmod 644 "$$tmp"; \
	mv "$$tmp" app/openapi.yaml

DAST_OUT ?= dast-report
.PHONY: dast
dast: .env.secure
	./scripts/dast.sh "$(DAST_OUT)"

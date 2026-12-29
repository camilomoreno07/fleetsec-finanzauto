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

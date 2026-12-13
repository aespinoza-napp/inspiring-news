# Thin wrapper over scripts/check.sh and scripts/dev.sh so `make check`/
# `make dev` work too. The scripts are the source of truth - they run
# anywhere bash does, including Git Bash on Windows where make usually
# is not installed.

.PHONY: check fast slow graph backend frontend init dev dev-docker stop update-app update-site update-news thesis

check:
	@./scripts/check.sh all

fast:
	@./scripts/check.sh fast

backend:
	@./scripts/check.sh backend

frontend:
	@./scripts/check.sh frontend

slow:
	@./scripts/check.sh slow

graph:
	@./scripts/check.sh graph

# Every component's settings from .env_global (secrets generated on
# first run). dev runs it too.
init:
	@./scripts/init_env.sh

# Runs the app: docker services (backend, inference, searxng, neo4j)
# plus the frontend dev server. Not verification - see scripts/check.sh
# for that.
dev:
	@./scripts/dev.sh all

# Docker services only, detached - e.g. to run frontend separately in
# its own terminal.
dev-docker:
	@./scripts/dev.sh docker

stop:
	@./scripts/dev.sh stop

# After each publication on the site: both flows, the published one (the
# site's posts into the app) then the discovery one (the news proposed).
update-app:
	@./scripts/update_app.sh

update-site:
	@./scripts/update_site.sh

update-news:
	@./scripts/update_news.sh

# The thesis's PDF, in a TeX Live container (no LaTeX on this laptop).
thesis:
	@./scripts/build_thesis.sh

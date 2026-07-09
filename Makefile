.PHONY: help check mt5-config mt5-up mt5-down mt5-status mt5-logs smoke smoke-dry up down status logs desk-dev desk-up gen-vapid obs-up lan-urls soak-ready sync-symbols

ROOT := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
MT5  := $(ROOT)infra/mt5-httpapi

help:
	@echo "frxagents — Phase 0 commands"
	@echo ""
	@echo "  make check        Host prerequisites (KVM, Docker, RAM, config)"
	@echo "  make mt5-config   Seed config.yaml from Exness demo template"
	@echo "  make mt5-up       Start Windows VM + MT5 stack (~10 min first run)"
	@echo "  make mt5-down     Stop MT5 stack"
	@echo "  make mt5-status   MT5 stack health"
	@echo "  make mt5-logs     Follow MT5 container logs"
	@echo "  make smoke-dry    API smoke test (no orders)"
	@echo "  make smoke        API smoke test incl. micro buy/close"
	@echo ""
	@echo "  make up           Start frxagents stack (watchdog, trader, api, dashboard, ...)"
	@echo "  make gen-vapid     Generate Web Push VAPID keys for .env"
	@echo "  make obs-up        Start Prometheus + Grafana + alerter"
	@echo "  make desk-up      Build and start trading desk container (:8503)"
	@echo "  make soak-ready     MT5 check + clear stale halt for demo soak"
	@echo "  make sync-symbols   Sync MT5 symbol catalog to Postgres"
	@echo "  make down         Stop frxagents stack"
	@echo "  make status       Container status"
	@echo "  make logs         Follow logs"
	@echo "  make migrate      Apply DB migrations"
	@echo "  make backup       Postgres dump to data/backups/"
	@echo "  make backtest     Offline strategy backtest via MT5 history"
	@echo "  make walkforward  Walk-forward SR param search (offline)"
	@echo ""
	@echo "  make live-preflight  Check gates before live trading"
	@echo "  make live-up         Start stack with live profile (.env.live required)"

check:
	bash scripts/phase0-check.sh

mt5-config:
	@if [ -f "$(MT5)/config/config.yaml" ]; then \
		echo "config.yaml already exists — edit $(MT5)/config/config.yaml"; \
	else \
		cp "$(MT5)/config/config.exness.demo.example.yaml" "$(MT5)/config/config.yaml"; \
		echo "Created $(MT5)/config/config.yaml — EDIT login, server, password, api_token"; \
	fi
	@if [ ! -f "$(MT5)/config/setup.bat" ] && [ -f "$(MT5)/config/setup.bat.example" ]; then \
		cp "$(MT5)/config/setup.bat.example" "$(MT5)/config/setup.bat"; \
	fi

mt5-up: mt5-config
	@echo "Starting mt5-httpapi (first boot installs Windows + MT5)..."
	@if [ ! -f "$(MT5)/data/win.iso" ]; then \
		echo "Downloading tiny11 ISO (~4GB) with wget — this takes a while..."; \
		mkdir -p "$(MT5)/data"; \
		wget -c -O "$(MT5)/data/win.iso" \
			"https://archive.org/download/tiny-11-NTDEV/tiny11%2023H2%20x64.iso"; \
	fi
	cd "$(MT5)" && ./run.sh

mt5-down:
	cd "$(MT5)" && docker compose down

mt5-status:
	cd "$(MT5)" && ./test.sh

mt5-logs:
	cd "$(MT5)" && docker compose logs -f

smoke-dry:
	set -a && . ./.env && set +a && MT5_API_URL=http://127.0.0.1:8888/exness/demo python3 scripts/smoke_mt5.py --dry-run --symbol XAUUSDm

smoke:
	set -a && . ./.env && set +a && MT5_API_URL=http://127.0.0.1:8888/exness/demo python3 scripts/smoke_mt5.py --symbol XAUUSDm

up:
	docker compose up -d --build

down:
	docker compose down

status:
	docker compose ps

logs:
	docker compose logs -f

migrate:
	docker compose exec -T postgres psql -U frx -d frxagents < db/migrations/002_indexes.sql
	docker compose exec -T postgres psql -U frx -d frxagents < db/migrations/003_promotion_snapshots.sql
	docker compose exec -T postgres psql -U frx -d frxagents < db/migrations/004_symbol_registry.sql

sync-symbols:
	docker compose exec -T api python scripts/sync_symbols.py

soak-ready:
	bash scripts/soak-ready.sh

backup:
	bash scripts/pg_backup.sh

backtest:
	set -a && . ./.env && set +a && MT5_API_URL=http://127.0.0.1:8888/exness/demo python3 analytics/backtest.py --symbol XAUUSDm

walkforward:
	set -a && . ./.env && set +a && MT5_API_URL=http://127.0.0.1:8888/exness/demo python3 analytics/walkforward.py --symbol XAUUSDm

live-preflight:
	bash scripts/live-preflight.sh

live-up: live-preflight
	docker compose -f docker-compose.yml -f docker-compose.live.yml --env-file .env --env-file .env.live up -d --build

live-down:
	docker compose -f docker-compose.yml -f docker-compose.live.yml down

desk-dev:
	cd ui/desk && npm run dev

desk-up:
	docker compose up -d --build desk api

gen-vapid:
	python3 scripts/gen_vapid.py

obs-up:
	docker compose up -d --build api alerter prometheus grafana

lan-urls:
	bash scripts/lan-urls.sh

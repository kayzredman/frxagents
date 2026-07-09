# Phase 0 — MT5 bootstrap runbook

**Goal:** Windows VM + Exness demo MT5 + REST API responding on `http://127.0.0.1:8888`.

## Prerequisites (you)

0. **Docker Engine (not Docker Desktop)** — required for KVM:
   ```bash
   docker context use default
   docker run --rm --device /dev/kvm alpine ls -l /dev/kvm   # must show /dev/kvm
   ```

1. **Exness demo MT5 credentials** from Personal Area → expand account card:
   - MT5 login number
   - Server (exact string, e.g. `Exness-MT5Trial9`)
   - Trading password (not Personal Area login password)

2. **MT5 installer** — download from Exness, save as:
   ```
   infra/mt5-httpapi/mt5installers/mt5setup-exness.exe
   ```

3. **API token** — generate once:
   ```bash
   openssl rand -hex 32
   ```
   Put the same value in `infra/mt5-httpapi/config/config.yaml` → `api_token` and in `.env` → `MT5_API_TOKEN`.

## Commands (automated)

```bash
cd /home/use01/Desktop/Builds/frxagents

# 1. Verify host
make check

# 2. Create config.yaml from template (then edit credentials)
make mt5-config
nano infra/mt5-httpapi/config/config.yaml

# 3. Start stack (first run ~10–30 min: downloads tiny11, installs Windows + MT5)
make mt5-up

# 4. Watch install progress
make mt5-logs
# OR browser: http://127.0.0.1:8006  (noVNC)

# 5. When healthy — verify API
make mt5-status
make smoke-dry

# 6. Micro live order on demo (0.01 lot via volume_min)
export MT5_API_TOKEN=<your token>
make smoke
```

## noVNC checklist (first boot)

- [ ] Windows desktop visible
- [ ] MT5 terminal open and logged into Exness demo
- [ ] **Algo Trading** button is **green**
- [ ] `XAUUSDm` visible in Market Watch

## Troubleshooting

| Issue | Action |
|-------|--------|
| Low RAM warning | Close browsers/IDEs; host has limited free RAM |
| `config.yaml not found` | `make mt5-config` then edit |
| 401 on API | Sync `api_token` in config.yaml and `MT5_API_TOKEN` |
| Order retcode ≠ 10009 | Check symbol suffix (`m` for Standard), algo trading on |
| KVM error | Confirm `/dev/kvm` and user in `docker` + `kvm` groups |

## After Phase 0 passes

Phase 1 (P0 foundation): redis, postgres, watchdog, dashboard with auth, modular risk — see [PLAN.md](PLAN.md).

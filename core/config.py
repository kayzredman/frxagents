from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    trading_mode: str = "demo"
    mt5_api_url: str = "http://host.docker.internal:8888/exness/demo"
    mt5_api_token: str = ""

    active_symbols: str = "XAUUSDm,EURUSDm"
    primary_timeframe: str = "M5"
    poll_interval_sec: int = 60
    magic_number: int = 20260709

    max_daily_loss_pct: float = 3.0
    max_account_drawdown_pct: float = 10.0
    max_positions: int = 2
    manual_approve: bool = False
    shadow_mode: bool = True
    auto_trade: bool = True

    redis_url: str = "redis://redis:6379/0"
    database_url: str = "postgresql://frx:frx@postgres:5432/frxagents"

    dashboard_user: str = "admin"
    dashboard_password: str = "change-me"

    git_commit: str = "dev"
    image_tag: str = "local"

    watchdog_interval_sec: int = 30
    max_api_failures: int = 12
    watchdog_stale_tick_sec: int = 300
    halt_auto_recover_ok_count: int = 3

    mt5_request_timeout_sec: float = 45.0
    mt5_connect_timeout_sec: float = 5.0
    mt5_max_retries: int = 3

    strategy_config_dir: str = "/app/config/strategies"
    news_config_path: str = "/app/config/news.json"
    weekend_close_symbols: str = "XAUUSDm"
    max_spread_xauusd: int = 300
    max_spread_eurusd: int = 30
    bar_count: int = 200
    loss_streak_limit: int = 3
    loss_cooldown_hours: int = 24
    reconciliation_interval_sec: int = 60
    reconciliation_drift_tolerance: float = 5.0
    reconciliation_drift_halt_cycles: int = 2
    pending_ttl_sec: int = 3600
    live_stack_active: bool = False

    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_claims_email: str = "mailto:admin@frxagents.local"
    symbol_profile_path: str = "/app/config/symbols/demo.yaml"
    symbol_registry_sync_sec: int = 86400
    walkforward_interval_sec: int = 604800
    walkforward_symbols: str = "XAUUSDm"
    metrics_collector_interval_sec: int = 60

    @property
    def walkforward_symbol_list(self) -> list[str]:
        return [s.strip() for s in self.walkforward_symbols.split(",") if s.strip()]

    @field_validator("vapid_private_key", mode="before")
    @classmethod
    def _unescape_vapid_pem(cls, value: object) -> object:
        if isinstance(value, str):
            return value.replace("\\n", "\n")
        return value

    @property
    def symbols(self) -> list[str]:
        return [s.strip() for s in self.active_symbols.split(",") if s.strip()]

    @property
    def weekend_close_symbol_set(self) -> set[str]:
        return {s.strip() for s in self.weekend_close_symbols.split(",") if s.strip()}

    def assert_live_safety(self) -> None:
        if self.trading_mode != "live":
            return
        if not self.live_stack_active:
            raise RuntimeError("TRADING_MODE=live requires docker-compose.live.yml (LIVE_STACK_ACTIVE=true)")
        if self.max_positions > 1:
            raise RuntimeError("live mode max_positions must be 1 during pilot")
        if len(self.symbols) > 1:
            raise RuntimeError("live mode allows one symbol during pilot")

    def mt5_client_kwargs(self) -> dict:
        return {
            "timeout": self.mt5_request_timeout_sec,
            "connect_timeout": self.mt5_connect_timeout_sec,
            "max_retries": self.mt5_max_retries,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()

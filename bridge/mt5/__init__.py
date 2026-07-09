from bridge.mt5.client import Mt5HttpClient
from bridge.mt5.types import SymbolInfo
from bridge.mt5.volume import lots_to_mt5_volume


def client_from_settings(settings) -> Mt5HttpClient:
    return Mt5HttpClient(
        settings.mt5_api_url,
        settings.mt5_api_token,
        **settings.mt5_client_kwargs(),
    )


__all__ = ["Mt5HttpClient", "SymbolInfo", "client_from_settings", "lots_to_mt5_volume"]

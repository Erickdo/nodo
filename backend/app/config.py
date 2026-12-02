"""Configuración central. Todo se lee de variables de entorno (ver .env.example)."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- General ---
    portal_name: str = "NODO"  # nombre comercial del portal (independiente del desarrollador)
    app_env: str = "development"
    log_level: str = "INFO"
    public_site_url: str = "http://localhost"
    cors_origins: str = "http://localhost,http://localhost:3000"
    admin_token: str = ""  # requerido para /api/v1/admin/*

    # --- Actualizaciones desde el portal ---
    update_repo: str = "Erickdo/nodo"  # repositorio público de GitHub (owner/nombre)
    update_branch: str = "main"

    # --- Infraestructura ---
    database_url: str = "postgresql+asyncpg://nodo:nodo@localhost:5432/nodo"
    redis_url: str = "redis://localhost:6379/0"

    # --- Recopilación ---
    default_poll_seconds: int = Field(600, ge=60)  # 10 min por defecto
    scheduler_tick_seconds: int = Field(30, ge=5)
    max_concurrent_fetches: int = Field(6, ge=1, le=32)
    http_timeout_seconds: float = 20.0
    http_max_retries: int = 2
    max_item_age_hours: int = 72  # no se ingieren noticias más antiguas
    user_agent: str = "NodoNewsBot/1.0 (+https://example.com/bot)"  # pon aquí la URL real de tu portal

    # Fuentes opcionales
    enable_google_news: bool = False  # revisar términos de Google News antes de activarlo en producción
    guardian_api_key: str = ""
    newsapi_key: str = ""  # premium
    gnews_api_key: str = ""  # premium
    hn_min_points: int = 120
    hn_max_items: int = 40

    # --- IA ---
    # "auto": usa Anthropic si hay clave; si no, el traductor local (LibreTranslate) si está configurado.
    ai_provider: str = "auto"  # auto | anthropic | libretranslate | none
    libretranslate_url: str = ""  # p. ej. http://translator:5000
    libretranslate_api_key: str = ""
    anthropic_api_key: str = ""
    ai_model: str = "claude-haiku-5-5"
    ai_max_per_cycle: int = 40
    ai_on_demand_per_minute: int = 20  # resúmenes generados al abrir una noticia
    ai_concurrency: int = 3
    ai_timeout_seconds: float = 45.0
    ai_max_attempts: int = 3

    # --- Clasificación TOP ---
    recency_half_life_hours: float = 12.0
    top1_min_score: float = 60.0
    top1_max_age_hours: float = 24.0
    top2_min_score: float = 42.0
    top2_max_age_hours: float = 48.0
    breaking_max_age_hours: float = 6.0
    breaking_min_score: float = 55.0
    cluster_window_hours: int = 48

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def ai_mode(self) -> str:
        """Proveedor efectivo: anthropic | libretranslate | none."""
        p = self.ai_provider.lower()
        if p == "none":
            return "none"
        if p in ("anthropic", "auto") and self.anthropic_api_key:
            return "anthropic"
        if self.libretranslate_url:  # sin clave de IA, se usa el traductor local
            return "libretranslate"
        return "none"

    @property
    def ai_enabled(self) -> bool:
        return self.ai_mode != "none"


@lru_cache
def get_settings() -> Settings:
    return Settings()

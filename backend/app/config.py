from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration de l'application, lue depuis les variables d'environnement / .env.

    Voir .env.example pour la liste complete et des commentaires sur chaque valeur.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://callback:callback@localhost:5432/callback"

    jwt_secret_key: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7  # 7 jours

    llm_provider: str = "mock"  # mock | ollama | openai | gemini

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"
    ollama_embed_model: str = "nomic-embed-text"

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embed_model: str = "text-embedding-3-small"

    gemini_api_key: str = ""
    gemini_live_model: str = "gemini-3.8-live"
    gemini_text_model: str = "gemini-flash-latest"
    # Essayes dans l'ordre si le modele ci-dessus est surcharge ou a court de quota. Vide = aucun.
    gemini_fallback_models: str = "gemini-3.5-flash-lite,gemini-3.6-flash"
    gemini_embed_model: str = "gemini-embedding-001"
    gemini_voice_map_claire: str = "Aoede"
    gemini_voice_map_marc: str = "Charon"
    gemini_voice_map_lea: str = "Kore"
    gemini_voice_map_jade: str = "Leda"
    gemini_voice_map_hugo: str = "Puck"

    # Demo sans compte : nombre de demos avec IA par 24 h (3 appels chacune). Au-dela, la demo
    # continue avec des questions ecrites d'avance. 0 = jamais d'IA dans la demo.
    demo_daily_ai_sessions: int = 3
    demo_ai_sessions_per_visitor: int = 2

    frontend_origin: str = "http://localhost:5173"

    # Envoi des emails (mot de passe oublie). Tant que smtp_host ou email_from est vide, rien
    # n'est envoye : le lien s'affiche dans le terminal du backend.
    smtp_host: str = ""
    smtp_port: int = 587  # 587 = STARTTLS, 465 = TLS direct
    smtp_user: str = ""
    smtp_password: str = ""
    email_from: str = ""
    password_reset_expire_minutes: int = 60

    @property
    def gemini_fallback_list(self) -> list[str]:
        return [m.strip() for m in self.gemini_fallback_models.split(",") if m.strip()]

    @property
    def email_enabled(self) -> bool:
        return bool(self.smtp_host and self.email_from)

    def gemini_voice_for(self, persona: str) -> str:
        return {
            "claire": self.gemini_voice_map_claire,
            "marc": self.gemini_voice_map_marc,
            "lea": self.gemini_voice_map_lea,
            "jade": self.gemini_voice_map_jade,
            "hugo": self.gemini_voice_map_hugo,
        }.get(persona, "Aoede")


@lru_cache
def get_settings() -> Settings:
    return Settings()

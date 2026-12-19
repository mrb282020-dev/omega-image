from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "OMEGA AI"
    environment: str = "development"
    database_path: str = "./data/omega.db"
    workspace_root: str = "./workspace"
    # Comma-separated numeric Telegram IDs allowed to approve sensitive actions.
    admin_telegram_ids: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "auto"
    # Optional free fallbacks (no card needed): Groq, Cloudflare Workers AI, OpenRouter.
    groq_api_key: str = ""
    groq_model: str = "qwen/qwen3.8-27b"
    hf_space_url: str = ""
    hf_space_first: bool = False
    cf_account_id: str = ""
    cf_api_token: str = ""
    cf_model: str = "@cf/qwen/qwen3.8-27b"
    openrouter_api_key: str = ""
    openrouter_model: str = "qwen/qwen3.8-27b:free"
    telegram_bot_token: str = ""
    app_api_key: str = ""
    max_command_seconds: int = 15
    max_output_chars: int = 12000
    max_agent_steps: int = 10
    # 3.5.460: an approval is good for minutes, not forever. A month-old unused approval must
    # never execute today.
    approval_ttl_minutes: int = 30
    history_messages: int = 40
    timezone: str = "Africa/Cairo"
    # Running python/pytest is NOT a real sandbox. Off by default; when on, every
    # command still needs a human approval. Use Docker (see README) for isolation.
    allow_code_execution: bool = False
    # Sandboxed experiments: a process jail with rlimits and a scrubbed env, not a container.
    allow_sandbox: bool = True
    sandbox_url: str = ""
    sandbox_key: str = ""
    max_sandbox_seconds: int = 30
    sandbox_memory_mb: int = 512
    enable_planning: bool = True
    enable_reflection: bool = True
    enable_worker: bool = False
    # WhatsApp Cloud API (Meta Graph API): sending needs token + phone number id
    whatsapp_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_api_version: str = "v23.0"
    whatsapp_verify_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_allowed_numbers: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def admin_ids(self) -> set:
        result = set()
        for raw in self.admin_telegram_ids.split(","):
            raw = raw.strip()
            if raw.isdigit():
                result.add(int(raw))
        return result

    @property
    def whatsapp_numbers(self) -> set:
        return {n.strip() for n in self.whatsapp_allowed_numbers.split(",") if n.strip()}

    def ensure_dirs(self) -> None:
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.workspace_root).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings

import os
import sys
import json
import logging
from dataclasses import dataclass, field
from typing import Tuple, Dict, Any, List, Optional

logger = logging.getLogger(__name__)

OPENROUTER_MODEL = "google/gemini-3.5-flash-lite"
GROQ_VISION_MODEL = "qwen/qwen3.8-27b"

PROVIDER_PRESETS: Dict[str, Dict[str, Any]] = {
    "native": {
        "base_url": "",
        "default_model": "Built-in Rules + Local PP-OCR",
        "description": "Uses local OCR and built-in rules. Try a vision model for faint stamps, handwriting, or difficult layouts.",
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "default_model": "gemma4:e4b",
        "description": "Start Ollama and install your chosen vision model with ollama pull <model ID>.",
        "models": [
            ("gemma4:e4b", "Gemma 4 E4B", "Local vision for everyday scans"),
            ("gemma4:e2b", "Gemma 4 E2B", "Smaller download for lower-memory PCs"),
        ],
    },
    "lmstudio": {
        "base_url": "http://localhost:1234/v1",
        "default_model": "",
        "description": "Start the LM Studio server, load a vision model, and paste its model ID.",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": OPENROUTER_MODEL,
        "description": "Choose a vision model for scanned PDFs. The selected model receives page images and extracted text.",
        "models": [
            (OPENROUTER_MODEL, "Gemini 3.5 Flash Lite", "Start here for routine scans"),
            ("google/gemini-3.8-flash", "Gemini 3.8 Flash", "Try on dense layouts or difficult scans"),
            ("qwen/qwen3.8-27b", "Qwen3.8 27B", "Open-weight vision option"),
        ],
    },
    "deepseek": {
        "base_url": "https://api.deepseek.com",
        "default_model": "deepseek-flash",
        "description": "Use DeepSeek’s direct API with a model that accepts image input.",
        "models": [("deepseek-flash", "DeepSeek V4.1 Flash", "Direct API with image input")],
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-6-luna",
        "description": "Use Luna for routine extraction or try Terra on layouts that need more visual reasoning.",
        "models": [
            ("gpt-6-luna", "GPT-6 Luna", "Routine extraction at volume"),
            ("gpt-6.1-terra", "GPT-6.1 Terra", "Visual reasoning for harder layouts"),
        ],
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": GROQ_VISION_MODEL,
        "description": "Groq’s Qwen vision model accepts up to three images per request.",
        "models": [(GROQ_VISION_MODEL, "Qwen3.8 27B", "Image input through Groq")],
    },
    "custom": {
        "base_url": "",
        "default_model": "",
        "description": "Enter your server’s API base URL and a model ID. Scans work best with image input support.",
    },
}

@dataclass
class PipelineConfig:
    """
    Configuration settings for the automated file-driven AI pipeline.
    """
    watch_directories: List[str] = field(default_factory=lambda: [os.getcwd()])
    watch_directory: Optional[str] = None
    clients_directory: Optional[str] = None
    
    allowed_extensions: Tuple[str, ...] = ('.txt', '.json', '.md', '.csv', '.log', '.pdf')
    ignored_extensions: Tuple[str, ...] = ('.tmp', '.part', '.crdownload', '.swp', '.lock')
    
    stability_timeout: int = 30
    stability_poll_interval: float = 0.5
    
    provider: str = "native"
    api_key: str = field(default_factory=lambda: os.environ.get("AI_API_KEY", ""))
    base_url: str = field(default_factory=lambda: os.environ.get("AI_BASE_URL", ""))
    model_name: str = field(default_factory=lambda: os.environ.get("AI_MODEL", "Built-in Rules + Local PP-OCR"))
    
    num_workers: int = 2
    max_retries: int = 3
    backoff_factor: float = 1.5
    max_backoff_delay: float = 30.0
    max_payload_length: int = 4000
    enable_wrapup: bool = False
    update_clients_docx: bool = False
    enable_active_client: bool = True
    
    def __post_init__(self):
        if self.watch_directory:
            self.watch_directories = [self.watch_directory]
        elif self.watch_directories:
            self.watch_directory = self.watch_directories[0]

    def apply_provider_preset(self, provider_name: str):
        provider_name = provider_name.lower()
        if provider_name in PROVIDER_PRESETS:
            preset = PROVIDER_PRESETS[provider_name]
            self.provider = provider_name
            self.base_url = preset["base_url"]
            self.model_name = preset["default_model"]

    @classmethod
    def load(cls, settings_file: str = "settings.json") -> "PipelineConfig":
        """
        Loads configuration from settings.json if present, merged with environment variables.
        """
        config = cls()
        
        if os.path.exists(settings_file):
            try:
                with open(settings_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                if "watch_directories" in data and isinstance(data["watch_directories"], list):
                    config.watch_directories = data["watch_directories"]
                    config.watch_directory = config.watch_directories[0] if config.watch_directories else os.getcwd()
                elif "watch_directory" in data:
                    config.watch_directories = [data["watch_directory"]]
                    config.watch_directory = data["watch_directory"]

                if "clients_directory" in data:
                    config.clients_directory = data["clients_directory"]
                if "provider" in data:
                    config.apply_provider_preset(data["provider"])
                if "api_key" in data:
                    config.api_key = data["api_key"]
                if "base_url" in data:
                    config.base_url = data["base_url"]
                if "model_name" in data:
                    config.model_name = data["model_name"]
                if "num_workers" in data:
                    config.num_workers = int(data["num_workers"])
                if "stability_timeout" in data:
                    config.stability_timeout = int(data["stability_timeout"])
                if "enable_wrapup" in data:
                    config.enable_wrapup = bool(data["enable_wrapup"])
                if "update_clients_docx" in data:
                    config.update_clients_docx = bool(data["update_clients_docx"])
                if "enable_active_client" in data:
                    config.enable_active_client = bool(data["enable_active_client"])
                elif "disable_active_client" in data:
                    config.enable_active_client = not bool(data["disable_active_client"])

                logger.info(f"Loaded configuration settings from {settings_file}")
            except Exception as e:
                logger.error(f"Error loading {settings_file}: {e}")

        # Environment variable overrides
        if os.environ.get("WATCH_DIR"):
            config.watch_directories = [os.environ.get("WATCH_DIR")]
            config.watch_directory = os.environ.get("WATCH_DIR")
        if os.environ.get("CLIENTS_DIR"):
            config.clients_directory = os.environ.get("CLIENTS_DIR")
        if os.environ.get("AI_API_KEY"):
            config.api_key = os.environ.get("AI_API_KEY")
        provider_override = os.environ.get("AI_PROVIDER", "").lower()
        if provider_override and provider_override != config.provider:
            config.apply_provider_preset(provider_override)
        if os.environ.get("AI_BASE_URL"):
            config.base_url = os.environ["AI_BASE_URL"]
        if os.environ.get("AI_MODEL"):
            config.model_name = os.environ["AI_MODEL"]
        if os.environ.get("ENABLE_WRAPUP"):
            config.enable_wrapup = os.environ.get("ENABLE_WRAPUP").lower() in ("true", "1", "yes")
        if os.environ.get("ENABLE_ACTIVE_CLIENT"):
            config.enable_active_client = os.environ.get("ENABLE_ACTIVE_CLIENT").lower() in ("true", "1", "yes")
        elif os.environ.get("DISABLE_ACTIVE_CLIENT"):
            config.enable_active_client = os.environ.get("DISABLE_ACTIVE_CLIENT").lower() not in ("true", "1", "yes")
            
        return config

    def to_dict(self) -> Dict[str, Any]:
        """
        Exports the configuration as a dictionary suitable for JSON serialization.
        """
        return {
            "watch_directories": self.watch_directories,
            "clients_directory": self.clients_directory,
            "provider": self.provider,
            "model_name": self.model_name,
            "base_url": self.base_url,
            "api_key": self.api_key,
            "num_workers": self.num_workers,
            "stability_timeout": self.stability_timeout,
            "enable_wrapup": self.enable_wrapup,
            "update_clients_docx": self.update_clients_docx,
            "enable_active_client": self.enable_active_client
        }

    def save(self, settings_file: str = "settings.json") -> None:
        """
        Saves current configuration to settings_file.
        """
        data = self.to_dict()
        with open(settings_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        logger.info(f"Saved configuration to {settings_file}")

    @classmethod
    def from_env(cls) -> "PipelineConfig":
        return cls.load("settings.json")

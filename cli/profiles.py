import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

CONFIG_DIR = Path.home() / ".llm-engine"
CONFIG_FILE = CONFIG_DIR / "config.yaml"

class Profile(BaseModel):
    name: str
    base_url: str = "http://localhost:8000"
    api_key: Optional[str] = None
    organization_id: Optional[str] = None

class Config(BaseModel):
    active_profile: str = "default"
    profiles: Dict[str, Profile] = Field(default_factory=lambda: {"default": Profile(name="default")})

def load_config() -> Config:
    if not CONFIG_FILE.exists():
        return Config()
    try:
        with open(CONFIG_FILE, "r") as f:
            data = yaml.safe_load(f) or {}
            return Config(**data)
    except Exception:
        return Config()

def save_config(config: Config):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        yaml.safe_dump(config.model_dump(), f)

def get_active_profile() -> Profile:
    config = load_config()
    return config.profiles.get(config.active_profile, Profile(name="default"))

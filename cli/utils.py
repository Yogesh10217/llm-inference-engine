import sys
import os
from pathlib import Path
from .profiles import get_active_profile

# Ensure sdk is in path if running from source
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "sdk", "python")))

try:
    from llm_engine.client import LLMEngineClient
except ImportError:
    # Mock fallback if sdk not found
    class LLMEngineClient:
        def __init__(self, *args, **kwargs):
            raise ImportError("LLMEngine Python SDK is not installed or found.")

def get_client() -> LLMEngineClient:
    profile = get_active_profile()
    return LLMEngineClient(
        base_url=profile.base_url,
        api_key=profile.api_key
    )

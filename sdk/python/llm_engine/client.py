import httpx
from typing import Optional, Dict, Any, Generator

class ModelsClient:
    def __init__(self, client: httpx.Client):
        self._client = client
    def list(self) -> Dict[str, Any]:
        return self._client.get("/v1/models").json()

class ProvidersClient:
    def __init__(self, client: httpx.Client):
        self._client = client
    def health(self) -> Dict[str, Any]:
        return self._client.get("/v1/health").json() # Using main health endpoint

class PluginsClient:
    def __init__(self, client: httpx.Client):
        self._client = client
    def list(self) -> Dict[str, Any]:
        return self._client.get("/v1/plugins").json()

class RoutingClient:
    def __init__(self, client: httpx.Client):
        self._client = client
    def get(self) -> Dict[str, Any]:
        return self._client.get("/v1/routing").json()

class TracingClient:
    def __init__(self, client: httpx.Client):
        self._client = client
    def status(self) -> Dict[str, Any]:
        return self._client.get("/v1/tracing").json()

class LLMEngineClient:
    def __init__(self, base_url: str = "http://localhost:8000", api_key: Optional[str] = None):
        self.base_url = base_url
        headers = {}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        self._client = httpx.Client(base_url=base_url, headers=headers)
        
        self.models = ModelsClient(self._client)
        self.providers = ProvidersClient(self._client)
        self.plugins = PluginsClient(self._client)
        self.routing = RoutingClient(self._client)
        self.tracing = TracingClient(self._client)
        
    def chat(self, model: str, messages: list, stream: bool = False) -> Any:
        payload = {"model": model, "messages": messages, "stream": stream}
        if stream:
            def _stream():
                with httpx.Client(base_url=self.base_url, headers=self._client.headers) as c:
                    with c.stream("POST", "/v1/chat/completions", json=payload) as response:
                        response.raise_for_status()
                        for line in response.iter_lines():
                            if line.startswith("data: "):
                                yield line[6:]
            return _stream()
        else:
            response = self._client.post("/v1/chat/completions", json=payload)
            response.raise_for_status()
            return response.json()

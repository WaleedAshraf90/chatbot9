import os
import json
from typing import Dict, Any, List, Tuple
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from pathlib import Path

PROVIDER_ENV = "PROVIDER"
MODEL_ENV = "MODEL_NAME"

def _load_dotenv_if_exists(dotenv_path: str = ".env") -> None:
    """
    Minimal .env loader using stdlib only.
    Only sets os.environ[key] if it's not already set.
    Accepts simple KEY=VALUE lines; ignores comments and blanks.
    """
    p = Path(dotenv_path)
    if not p.exists():
        return
    try:
        for raw in p.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and (key not in os.environ):
                os.environ[key] = val
    except Exception:
        # Do not crash on .env parse issues; rely on explicit envs instead.
        pass

def _request(url: str, headers: Dict[str, str], payload: Dict[str, Any]) -> tuple[Dict[str, Any], Dict[str, int]]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = Request(url, data=data, headers=headers, method="POST")
    try:
        with urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
            j = json.loads(body)
    except HTTPError as e:
        try:
            err = e.read().decode("utf-8", errors="replace")
        except Exception:
            err = str(e)
        raise RuntimeError(f"HTTPError {e.code}: {err}") from e
    except URLError as e:
        raise RuntimeError(f"URLError: {e}") from e

    usage = j.get("usage") or {}
    token_usage = {
        "prompt_tokens": int(usage.get("prompt_tokens") or 0),
        "completion_tokens": int(usage.get("completion_tokens") or 0),
        "total_tokens": int(usage.get("total_tokens") or 0),
    }
    return j, token_usage

def _assert_ascii_http_header(label: str, s: str) -> None:
    if s is None:
        return
    try:
        s.encode("latin-1")
    except UnicodeEncodeError:
        raise RuntimeError(
            f"{label} contains non-ASCII characters (smart quotes / hidden marks). "
            f"Please paste plain ASCII only."
        )

def _optional_org_project_headers() -> Dict[str, str]:
    """Include optional OpenAI org/project headers if provided."""
    hdrs: Dict[str, str] = {}
    org = os.getenv("OPENAI_ORG") or os.getenv("OPENAI_ORGANIZATION")
    proj = os.getenv("OPENAI_PROJECT")
    if org:
        _assert_ascii_http_header("OPENAI_ORG", org)
        hdrs["OpenAI-Organization"] = org
    if proj:
        _assert_ascii_http_header("OPENAI_PROJECT", proj)
        hdrs["OpenAI-Project"] = proj
    return hdrs

def _auto_provider_choice() -> str:
    """
    Decide provider when PROVIDER is unset or set to 'auto'.
    Priority:
      1) If OPENAI_API_KEY exists -> 'openai'
      2) Else if Azure triple exists -> 'azure'
      3) Else -> 'openai' (will error later with a clear message if key missing)
    """
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    if os.getenv("AZURE_OPENAI_ENDPOINT") and os.getenv("AZURE_OPENAI_API_KEY") and os.getenv("AZURE_OPENAI_DEPLOYMENT"):
        return "azure"
    return "openai"

# --- Module init: load .env early so later getenv sees values ---
_load_dotenv_if_exists()

def call_chat(messages: List[Dict[str, str]]) -> Tuple[Dict[str, Any], Dict[str, int], str, str]:
    # Offline fast path (for demos without keys)
    if (os.getenv("OFFLINE_MODE", "0") == "1"):
        mock = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "intent": "asset_count_total",
                        "params": {},
                        "confidence": 0.60
                    })
                }
            }],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        }
        return mock, {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}, "offline", "mock"

    raw_provider = (os.getenv(PROVIDER_ENV, "") or "").strip().lower()
    provider = _auto_provider_choice() if (not raw_provider or raw_provider == "auto") else raw_provider
    model = os.getenv(MODEL_ENV, "gpt-4o-mini")

    if provider == "azure":
        endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
        api_key = os.getenv("AZURE_OPENAI_API_KEY")
        deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")
        if not endpoint or not api_key or not deployment:
            raise RuntimeError("Missing Azure OpenAI env vars: AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, AZURE_OPENAI_DEPLOYMENT")

        _assert_ascii_http_header("AZURE_OPENAI_API_KEY", api_key)

        url = f"{endpoint.rstrip('/')}/openai/deployments/{deployment}/chat/completions?api-version=2024-02-15-preview"
        headers = {
            "Content-Type": "application/json",
            "api-key": api_key,
        }
        payload = {"messages": messages, "temperature": 0.1, "n": 1}
        j, usage = _request(url, headers, payload)
        # Report deployment as model for clarity in responses
        return j, usage, "azure", (deployment or model)

    # ---- OpenAI ----
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "Missing OPENAI_API_KEY. Set it in environment or a local .env file.\n"
            "Example .env:\n"
            "  PROVIDER=auto\n"
            "  OPENAI_API_KEY=sk-...\n"
            "  MODEL_NAME=gpt-4o-mini"
        )

    _assert_ascii_http_header("OPENAI_API_KEY", api_key)

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    headers.update(_optional_org_project_headers())

    url = "https://api.openai.com/v1/chat/completions"
    payload = {"model": model, "messages": messages, "temperature": 0.1, "n": 1}
    j, usage = _request(url, headers, payload)
    return j, usage, "openai", model

"""
RecoverIQ — Claude (Anthropic) on Microsoft Azure AI Foundry
Primary LLM provider. Exposes the same `chat_completion(...)` contract as GroqClient so
callers can swap providers without code changes.

Configuration (.env or environment):
  ANTHROPIC_FOUNDRY_API_KEY     required — Foundry resource key
  ANTHROPIC_FOUNDRY_BASE_URL    default https://recoveriq.services.ai.azure.com/anthropic
  ANTHROPIC_FOUNDRY_DEPLOYMENT  default claude-opus-5-5 (Foundry deployment name)
  ANTHROPIC_FOUNDRY_EFFORT      default medium (low | medium | high | xhigh | max)

When the key is missing the client returns {"success": False, "not_configured": True}
without making a network call, so the caller falls through to Groq.
"""

import json
import os
import re
from typing import Any, Dict, Optional

from src.agents.groq_client import _load_env_file

PROVIDER_ID = "azure_foundry"
PROVIDER_LABEL = "Azure AI Foundry"
DEFAULT_BASE_URL = "https://recoveriq.services.ai.azure.com/anthropic"
DEFAULT_DEPLOYMENT = "claude-opus-5-5"
DEFAULT_EFFORT = "medium"
VALID_EFFORTS = ("low", "medium", "high", "xhigh", "max")

# Claude thinks before answering and thinking tokens count against max_tokens,
# so the budget must be well above the size of the JSON answer itself.
MIN_MAX_TOKENS = 16000

_MODEL_LABELS = {
    "claude-opus-5-5": "Claude Opus 5.5",
    "claude-sonnet-5-5": "Claude Sonnet 5.5",
    "claude-haiku-5-5": "Claude Haiku 5.5",
}


def model_label(model_id: Optional[str]) -> str:
    if not model_id:
        return "Claude"
    return _MODEL_LABELS.get(model_id, model_id)


def _setting(name: str, env_file: Dict[str, str], default: str = "") -> str:
    return (os.getenv(name) or env_file.get(name) or default).strip()


def _parse_json_object(text: str) -> Any:
    """Parses a JSON object from model text, tolerating a ```json fence or stray prose."""
    s = (text or "").strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", s, re.DOTALL | re.IGNORECASE)
    if fence:
        s = fence.group(1)
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        start, end = s.find("{"), s.rfind("}")
        if start != -1 and end > start:
            return json.loads(s[start : end + 1])
        raise


class FoundryClaudeClient:
    provider = PROVIDER_ID
    provider_label = PROVIDER_LABEL

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        effort: Optional[str] = None,
    ):
        env_file = _load_env_file()
        self.api_key = api_key if api_key is not None else _setting("ANTHROPIC_FOUNDRY_API_KEY", env_file)
        self.base_url = base_url or _setting("ANTHROPIC_FOUNDRY_BASE_URL", env_file, DEFAULT_BASE_URL)
        self.model = model or _setting("ANTHROPIC_FOUNDRY_DEPLOYMENT", env_file, DEFAULT_DEPLOYMENT)
        eff = (effort or _setting("ANTHROPIC_FOUNDRY_EFFORT", env_file, DEFAULT_EFFORT)).lower()
        self.effort = eff if eff in VALID_EFFORTS else DEFAULT_EFFORT

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    @property
    def model_label(self) -> str:
        return model_label(self.model)

    def _result(self, **kw: Any) -> Dict[str, Any]:
        base = {"provider": PROVIDER_ID, "model": self.model, "content": None}
        base.update(kw)
        return base

    def chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool = False,
        temperature: float = 0.1,  # accepted for interface parity; Claude Opus 5.5 rejects sampling params
        timeout: int = 30,
        max_tokens: Optional[int] = None,
        reasoning_effort: Optional[str] = None,  # Groq-specific; Claude uses self.effort
    ) -> Dict[str, Any]:
        if not self.configured:
            return self._result(
                success=False,
                not_configured=True,
                error="not_configured:ANTHROPIC_FOUNDRY_API_KEY_missing",
            )
        try:
            import anthropic
            from anthropic import AnthropicFoundry
        except ImportError:
            return self._result(
                success=False,
                not_configured=True,
                error="not_configured:anthropic_package_not_installed",
            )

        system = system_prompt
        if json_mode:
            system += "\n\nRespond with a single JSON object only — no markdown fences, no commentary."

        try:
            client = AnthropicFoundry(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=float(max(timeout, 120)),
                max_retries=1,
            )
            message = client.messages.create(
                model=self.model,
                max_tokens=max(max_tokens or 0, MIN_MAX_TOKENS),
                system=system,
                messages=[{"role": "user", "content": user_prompt}],
                output_config={"effort": self.effort},
            )
        except anthropic.AuthenticationError as e:
            return self._result(success=False, error=f"authentication_error:{e.message}")
        except anthropic.NotFoundError as e:
            return self._result(success=False, error=f"deployment_not_found:{e.message}")
        except anthropic.RateLimitError as e:
            return self._result(success=False, error=f"rate_limited:{e.message}")
        except anthropic.APIStatusError as e:
            return self._result(success=False, error=f"api_error_{e.status_code}:{e.message}")
        except anthropic.APIConnectionError as e:
            return self._result(success=False, error=f"connection_error:{e}")
        except Exception as e:  # never let the primary provider break the pipeline
            return self._result(success=False, error=f"unexpected_error:{e}")

        u = message.usage
        in_tok = int(getattr(u, "input_tokens", 0) or 0)
        out_tok = int(getattr(u, "output_tokens", 0) or 0)
        usage = {
            # OpenAI-style keys so totals aggregate with Groq attempts
            "prompt_tokens": in_tok,
            "completion_tokens": out_tok,
            "total_tokens": in_tok + out_tok,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cache_read_input_tokens": int(getattr(u, "cache_read_input_tokens", 0) or 0),
            "cache_creation_input_tokens": int(getattr(u, "cache_creation_input_tokens", 0) or 0),
            "effort": self.effort,
        }
        meta = {
            "model": getattr(message, "model", None) or self.model,
            "usage": usage,
            "stop_reason": message.stop_reason,
            "request_id": getattr(message, "_request_id", None),
        }

        if message.stop_reason == "refusal":
            details = getattr(message, "stop_details", None)
            category = getattr(details, "category", None) if details else None
            return self._result(success=False, error=f"refusal:{category or 'unspecified'}", **meta)

        text = "".join(b.text for b in message.content if getattr(b, "type", None) == "text")
        if message.stop_reason == "max_tokens":
            return self._result(success=False, error="truncated:max_tokens_reached", raw_text=text, **meta)

        if not json_mode:
            return self._result(success=True, content=text, **meta)
        try:
            return self._result(success=True, content=_parse_json_object(text), **meta)
        except (json.JSONDecodeError, ValueError) as e:
            return self._result(success=False, error=f"invalid_json:{e}", raw_text=text, **meta)

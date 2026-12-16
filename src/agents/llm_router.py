"""
RecoverIQ — LLM provider chain.
Primary: Claude on Azure AI Foundry. Secondary: Groq.
Same `chat_completion(...)` contract as GroqClient; the response also says which
provider/model actually answered (`provider`, `model`, `display_name`) and why the
primary was skipped (`fallback_reason`).
"""

from typing import Any, Dict, List, Optional

from src.agents.foundry_client import FoundryClaudeClient
from src.agents.groq_client import GroqClient

GROQ_PROVIDER_ID = "groq"
GROQ_PROVIDER_LABEL = "Groq"


def display_name(provider: Optional[str], model: Optional[str]) -> str:
    """Human-readable label, e.g. 'Claude Opus 5.5 · Azure AI Foundry' or 'openai/gpt-oss-120b · Groq'."""
    if provider == FoundryClaudeClient.provider:
        from src.agents.foundry_client import model_label
        return f"{model_label(model)} · {FoundryClaudeClient.provider_label}"
    if provider == GROQ_PROVIDER_ID:
        return f"{model or 'unknown model'} · {GROQ_PROVIDER_LABEL}"
    return model or "LLM"


class LLMProviderChain:
    def __init__(
        self,
        primary: Optional[FoundryClaudeClient] = None,
        secondary: Optional[GroqClient] = None,
    ):
        self.primary = primary or FoundryClaudeClient()
        self.secondary = secondary or GroqClient()

    def chat_completion(self, system_prompt: str, user_prompt: str, **kwargs: Any) -> Dict[str, Any]:
        attempts: List[Dict[str, Any]] = []
        for provider_id, client in (
            (FoundryClaudeClient.provider, self.primary),
            (GROQ_PROVIDER_ID, self.secondary),
        ):
            resp = client.chat_completion(system_prompt=system_prompt, user_prompt=user_prompt, **kwargs) or {}
            model = resp.get("model") or getattr(client, "model", None)
            attempts.append({
                "provider": provider_id,
                "model": model,
                "success": bool(resp.get("success")),
                "error": resp.get("error"),
            })
            if resp.get("success") and resp.get("content"):
                out = dict(resp)
                out["provider"] = provider_id
                out["model"] = model
                out["display_name"] = display_name(provider_id, model)
                out["fallback_reason"] = attempts[0]["error"] if len(attempts) > 1 else None
                out["attempts"] = attempts
                return out
        return {
            "success": False,
            "content": None,
            "error": "; ".join(f"{a['provider']}: {a['error']}" for a in attempts),
            "attempts": attempts,
        }

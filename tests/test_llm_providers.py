"""Offline tests for the Claude-on-Azure-Foundry primary provider and the Groq fallback.
No network: the Anthropic Foundry client is replaced with a fake."""

import copy
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from contract_intelligence.extractor import MODEL_CASCADE, ContractExtractionEngine
from contract_intelligence.store import LocalJsonStore, persist_extraction, validate_record
from src.agents.foundry_client import FoundryClaudeClient
from src.agents.llm_router import LLMProviderChain, display_name
from src.agents.treaty_agent import TreatyIntelligenceAgent

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "test_contracts")
MARINE = os.path.join(DATA_DIR, "Synthetic_Marine_Energy_CatXL_Reinsurance_Contract_2026.pdf")

LLM_CONTENT = {
    "summary": {"umr": "N/A", "cedant": "Stub Cedant", "type": "Cat XL"},
    "fields": [{"id": "contract.currency", "val": "USD", "pg": 1, "q": None, "ov": False, "ov_note": None}],
}


def _message(text, stop_reason="end_turn", category=None):
    return SimpleNamespace(
        content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)],
        stop_reason=stop_reason,
        stop_details=SimpleNamespace(category=category) if category else None,
        model="claude-opus-5-5",
        usage=SimpleNamespace(input_tokens=1200, output_tokens=300, cache_read_input_tokens=0, cache_creation_input_tokens=0),
        _request_id="req_test",
    )


class FakeFoundry:
    """Stands in for anthropic.AnthropicFoundry; records constructor and request kwargs."""

    last_init = None
    last_create = None
    reply = None

    def __init__(self, **kwargs):
        FakeFoundry.last_init = kwargs
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        FakeFoundry.last_create = kwargs
        return FakeFoundry.reply


class GroqStub:
    model = "openai/gpt-oss-120b"

    def __init__(self, ok=True):
        self.ok, self.calls = ok, 0

    def chat_completion(self, **_kw):
        self.calls += 1
        if not self.ok:
            return {"success": False, "error": "offline", "content": None}
        return {"success": True, "provider": "groq", "model": self.model, "content": {"answer": 1}, "usage": {}}


class StubClient:
    def __init__(self, model, content=None, not_configured=False):
        self.model, self.content, self.not_configured = model, content, not_configured

    def chat_completion(self, **_kw):
        if self.not_configured:
            return {"success": False, "not_configured": True, "error": "not_configured:ANTHROPIC_FOUNDRY_API_KEY_missing"}
        return {
            "success": True,
            "content": copy.deepcopy(self.content),
            "model": self.model,
            "usage": {"prompt_tokens": 100, "completion_tokens": 40, "total_tokens": 140},
        }


class TestFoundryClient(unittest.TestCase):
    def setUp(self):
        self.client = FoundryClaudeClient(api_key="test-key", model="claude-opus-5-5", effort="medium")

    def _call(self, reply, **kw):
        FakeFoundry.reply = reply
        with patch("anthropic.AnthropicFoundry", FakeFoundry):
            return self.client.chat_completion(system_prompt="sys", user_prompt="usr", json_mode=True, **kw)

    def test_missing_key_skips_without_network(self):
        with patch("anthropic.AnthropicFoundry", side_effect=AssertionError("must not be constructed")):
            resp = FoundryClaudeClient(api_key="").chat_completion(system_prompt="s", user_prompt="u")
        self.assertFalse(resp["success"])
        self.assertTrue(resp["not_configured"])

    def test_json_reply_is_parsed_and_usage_normalised(self):
        resp = self._call(_message('```json\n{"a": 1}\n```'), max_tokens=3200, timeout=45, temperature=0.0)
        self.assertTrue(resp["success"])
        self.assertEqual(resp["content"], {"a": 1})
        self.assertEqual(resp["provider"], "azure_foundry")
        self.assertEqual(resp["usage"]["prompt_tokens"], 1200)
        self.assertEqual(resp["usage"]["total_tokens"], 1500)
        # Request shape: no sampling params (Opus 5.5 rejects them), room for thinking, effort set
        req = FakeFoundry.last_create
        self.assertNotIn("temperature", req)
        self.assertNotIn("thinking", req)
        self.assertGreaterEqual(req["max_tokens"], 16000)
        self.assertEqual(req["output_config"], {"effort": "medium"})
        self.assertEqual(req["model"], "claude-opus-5-5")
        self.assertEqual(FakeFoundry.last_init["api_key"], "test-key")
        self.assertTrue(FakeFoundry.last_init["base_url"].endswith("/anthropic"))

    def test_refusal_truncation_and_bad_json_are_failures(self):
        self.assertTrue(self._call(_message("", "refusal", "cyber"))["error"].startswith("refusal:cyber"))
        self.assertTrue(self._call(_message('{"a": ', "max_tokens"))["error"].startswith("truncated"))
        self.assertTrue(self._call(_message("not json at all"))["error"].startswith("invalid_json"))


class TestProviderChain(unittest.TestCase):
    def test_primary_answers_when_configured(self):
        primary = StubClient("claude-opus-5-5", {"x": 1})
        groq = GroqStub()
        resp = LLMProviderChain(primary=primary, secondary=groq).chat_completion("s", "u", json_mode=True)
        self.assertEqual(resp["provider"], "azure_foundry")
        self.assertEqual(resp["display_name"], "Claude Opus 5.5 · Azure AI Foundry")
        self.assertIsNone(resp["fallback_reason"])
        self.assertEqual(groq.calls, 0)

    def test_falls_back_to_groq(self):
        resp = LLMProviderChain(primary=StubClient("claude-opus-5-5", not_configured=True), secondary=GroqStub()).chat_completion("s", "u")
        self.assertEqual(resp["provider"], "groq")
        self.assertEqual(resp["display_name"], "openai/gpt-oss-120b · Groq")
        self.assertIn("not_configured", resp["fallback_reason"])

    def test_both_fail(self):
        resp = LLMProviderChain(primary=StubClient("m", not_configured=True), secondary=GroqStub(ok=False)).chat_completion("s", "u")
        self.assertFalse(resp["success"])
        self.assertIn("groq: offline", resp["error"])

    def test_treaty_agent_labels_the_model_used(self):
        agent = TreatyIntelligenceAgent(llm_client=LLMProviderChain(primary=StubClient("claude-opus-5-5", {"retention_usd": 1}), secondary=GroqStub()))
        data = agent.analyze_treaty("treaty text")
        self.assertEqual(data["extracted_by"], "LLM Agent (Claude Opus 5.5 · Azure AI Foundry)")
        self.assertEqual(data["llm_provider"], "azure_foundry")


class TestExtractorCascade(unittest.TestCase):
    def test_cascade_order_is_foundry_then_groq(self):
        self.assertEqual([p for p, _, _ in MODEL_CASCADE], ["azure_foundry", "groq", "groq", "groq"])

    def test_claude_result_is_attributed_and_record_validates(self):
        res = ContractExtractionEngine(MARINE, client_factory=lambda m: StubClient(m, LLM_CONTENT)).extract_contract()
        llm = res["llm"]
        self.assertEqual(llm["provider"], "azure_foundry")
        self.assertEqual(llm["model_display"], display_name("azure_foundry", MODEL_CASCADE[0][1]))
        self.assertIn(llm["model_display"], res["document"]["extraction_mode"])
        with tempfile.TemporaryDirectory() as tmp:
            record, _ = persist_extraction(res, MARINE, store=LocalJsonStore(tmp))
        self.assertEqual(validate_record(record), [])
        self.assertFalse(any(w.startswith("llm_cascade_fallback") for w in record["warnings"]))

    def test_unconfigured_primary_is_skipped_not_counted_as_failure(self):
        primary_model = MODEL_CASCADE[0][1]

        def factory(model_id):
            if model_id == primary_model:
                return StubClient(model_id, not_configured=True)
            return StubClient(model_id, LLM_CONTENT)

        res = ContractExtractionEngine(MARINE, client_factory=factory).extract_contract()
        llm = res["llm"]
        self.assertEqual(llm["provider"], "groq")
        self.assertEqual([a["skipped"] for a in llm["attempts"]], [True, False])
        with tempfile.TemporaryDirectory() as tmp:
            record, _ = persist_extraction(res, MARINE, store=LocalJsonStore(tmp))
        self.assertEqual(validate_record(record), [])
        self.assertIn(f"llm_provider_not_configured:azure_foundry:{primary_model}", record["warnings"])
        self.assertFalse(any(w.startswith("llm_cascade_fallback") for w in record["warnings"]))


if __name__ == "__main__":
    unittest.main()

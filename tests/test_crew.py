"""Tests for LLM selection in crew setup."""

from unittest.mock import patch

from src.crew import _get_llm


class TestGetLlm:
    """Unit tests for provider/model selection."""

    @patch("src.crew.LLM")
    def test_prefers_groq_when_key_present(self, mock_llm, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "groq-key")
        monkeypatch.setenv("CEREBRAS_API_KEY", "cerebras-key")

        _get_llm()

        mock_llm.assert_called_once_with(
            model="groq/llama-3.3-70b-versatile",
            api_key="groq-key",
            temperature=0.3,
        )

    @patch("src.crew.LLM")
    def test_falls_back_to_cerebras(self, mock_llm, monkeypatch):
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        monkeypatch.setenv("CEREBRAS_API_KEY", "cerebras-key")

        _get_llm()

        mock_llm.assert_called_once_with(
            model="cerebras/zai-glm-4.7",
            api_key="cerebras-key",
            temperature=0.3,
        )

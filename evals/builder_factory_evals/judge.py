"""Judge selection for the LLM-scored DeepEval metrics. Default is no judge: nothing leaves the machine."""

from __future__ import annotations

import os

from deepeval.models import DeepEvalBaseLLM


class NoJudge(DeepEvalBaseLLM):
    """Satisfies DeepEval's model slot in deterministic mode and fails loudly if a metric tries to call it."""

    def __init__(self) -> None:
        super().__init__(model="no-judge")

    def load_model(self):
        return None

    def generate(self, *_args, **_kwargs):
        raise RuntimeError("LLM judge disabled; set BF_EVAL_JUDGE to enable judged metrics")

    async def a_generate(self, *_args, **_kwargs):
        raise RuntimeError("LLM judge disabled; set BF_EVAL_JUDGE to enable judged metrics")

    def get_model_name(self) -> str:
        return "no-judge"


def _require(*names: str) -> dict[str, str]:
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        raise SystemExit(f"judge configuration incomplete; set {', '.join(missing)}")
    return {name: os.environ[name] for name in names}


def configured_judge(kind: str | None = None) -> tuple[str, DeepEvalBaseLLM | None]:
    """Return ``(label, model)``; model is ``None`` when judged metrics must not run."""
    kind = (kind or os.environ.get("BF_EVAL_JUDGE") or "none").lower()
    if kind == "none":
        return "none", None
    if kind == "azure":
        from deepeval.models import AzureOpenAIModel

        env = _require("AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT", "AZURE_OPENAI_API_VERSION")
        key = os.environ.get("AZURE_OPENAI_API_KEY")
        token_provider = None
        if not key:
            from azure.identity import DefaultAzureCredential, get_bearer_token_provider

            token_provider = get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default")
        model = AzureOpenAIModel(model=env["AZURE_OPENAI_DEPLOYMENT"], deployment_name=env["AZURE_OPENAI_DEPLOYMENT"],
                                 base_url=env["AZURE_OPENAI_ENDPOINT"], api_version=env["AZURE_OPENAI_API_VERSION"],
                                 api_key=key, azure_ad_token_provider=token_provider, temperature=0)
        return f"azure:{env['AZURE_OPENAI_DEPLOYMENT']}", model
    if kind == "ollama":
        from deepeval.models import OllamaModel

        env = _require("OLLAMA_MODEL")
        return f"ollama:{env['OLLAMA_MODEL']}", OllamaModel(model=env["OLLAMA_MODEL"], base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"), temperature=0)
    if kind == "openai":
        if os.environ.get("BF_EVAL_ALLOW_PUBLIC_JUDGE") != "1":
            raise SystemExit("BF_EVAL_JUDGE=openai sends traces to a public API; set BF_EVAL_ALLOW_PUBLIC_JUDGE=1 to confirm")
        from deepeval.models import OpenAIModel

        env = _require("OPENAI_API_KEY", "OPENAI_MODEL")
        return f"openai:{env['OPENAI_MODEL']}", OpenAIModel(model=env["OPENAI_MODEL"], temperature=0)
    raise SystemExit(f"unknown BF_EVAL_JUDGE {kind!r}; use none, azure, ollama, or openai")

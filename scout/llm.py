import os
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

load_dotenv()


def _model(name: str):
    if ":" in name:
        provider, model = name.split(":", 1)
        return init_chat_model(model, model_provider=provider, temperature=0)
    return init_chat_model(name, model_provider=os.getenv("LLM_PROVIDER", "anthropic"), temperature=0)


def get_llm():
    return _model(os.getenv("LLM_MODEL", "claude-sonnet-4-6"))


def structured(schema):
    """Structured output with retries, then an optional fallback model."""
    chain = get_llm().with_structured_output(schema).with_retry(stop_after_attempt=3)
    fb = os.getenv("FALLBACK_MODEL")
    if fb:
        chain = chain.with_fallbacks([_model(fb).with_structured_output(schema)])
    return chain

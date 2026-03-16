import os
from openai import OpenAI
from app.utils.llm_registry import LLM_PROVIDERS

def get_llm_client(model_key: str):
    config = LLM_PROVIDERS.get(model_key)
    if not config:
        # Default to OpenAI GPT-4 if not found
        config = LLM_PROVIDERS["gpt-4"]
        model_id = "gpt-4"
    else:
        # Allow overriding model_id via environment variable if configured
        model_id_env = config.get("model_id_env")
        if model_id_env and os.getenv(model_id_env):
            model_id = os.getenv(model_id_env)
        else:
            model_id = config.get("model_id", model_key)
    
    # Handle API key - for local providers, it might be optional
    api_key = None
    if config.get("api_key_env"):
        api_key = os.getenv(config["api_key_env"])
        # For local providers, if no API key is set, that's okay
        if not api_key and config.get("provider") == "local":
            api_key = "dummy-key"  # Some local providers accept any key or no key
    
    # Debug logging for provider selection
    print(f"[LLMClient] Using model: {model_key}, provider: {config.get('provider')}, base_url: {config.get('base_url')}, api_key_env: {config.get('api_key_env')}, api_key_set: {bool(api_key)}")
    
    client = OpenAI(
        api_key=api_key,
        base_url=config["base_url"] if config["base_url"] else None,
    )
    extra = {"extra_headers": config["extra_headers"]} if config["extra_headers"] else {}
    return client, model_id, extra 
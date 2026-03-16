LLM_PROVIDERS = {
    # OpenAI models
    "gpt-3.5-turbo": {
        "provider": "openai",
        "base_url": None,
        "api_key_env": "OPENAI_API_KEY",
        "extra_headers": {},
    },
    "gpt-4": {
        "provider": "openai",
        "base_url": None,
        "api_key_env": "OPENAI_API_KEY",
        "extra_headers": {},
    },
    "gpt-4o": {
        "provider": "openai",
        "base_url": None,
        "api_key_env": "OPENAI_API_KEY",
        "extra_headers": {},
    },
    # OpenRouter models (use model name as key)
    "deepseek-v3": {
        "provider": "openrouter",
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY",
        "extra_headers": {
            "HTTP-Referer": "<YOUR_SITE_URL>",
            "X-Title": "<YOUR_SITE_NAME>",
        },
        "model_id": "deepseek/deepseek-chat-v3-0324:free"
    },
    # Local GPT OSS models (Ollama, LM Studio, etc.)
    "gpt-oss": {
        "provider": "local",
        # Use OpenAI-compatible endpoint for Ollama/LM Studio
        # Ollama: http://localhost:11434/v1
        # LM Studio: http://localhost:1234/v1
        "base_url": "http://localhost:11434/v1",
        "api_key_env": "LOCAL_API_KEY",  # Optional; client will send a dummy key if missing
        "extra_headers": {},
        "model_id": "gpt-oss",              # Default; change to your local model name (e.g., "llama3", "mistral")
        "model_id_env": "LOCAL_MODEL_ID",   # Optional env var to override model_id without code changes
        # Either: `ollama pull gpt-oss` or set LOCAL_MODEL_ID to an installed model name
    },
    # Add more models/providers here as needed
} 
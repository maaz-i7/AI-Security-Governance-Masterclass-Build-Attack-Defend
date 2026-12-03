from config import load_config


def test_default_config_loads():
    config = load_config()

    assert config.app_title
    assert config.provider in {"ollama", "gemini"}
    assert config.ollama_base_url.startswith("http")
    assert config.ollama_model
    assert config.gemini_model
    assert "helpful AI chat assistant" in config.system_prompt
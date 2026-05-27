from app.core.config import Settings


def test_settings_loads_default_config():
    settings = Settings()

    assert settings.app_name == "10 KK AI Company OS"
    assert settings.app_env == "local"
    assert settings.database_url.startswith("postgresql+psycopg://")

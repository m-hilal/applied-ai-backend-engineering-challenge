"""Application configuration."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings."""

    redis_host: str = "redis"
    redis_port: int = 6379
    redis_db: int = 0
    task_queue_name: str = "workflow:tasks"
    redis_url: str = ""

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        if not self.redis_url:
            self.redis_url = f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    model_config = {"env_prefix": "APP_", "env_file": ".env"}

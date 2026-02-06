from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # OpenAI
    openai_api_key: str = Field(..., alias="OPENAI_API_KEY")

    # Redis
    redis_url: str = Field(..., alias="REDIS_URL")

    # CvPrep Backend
    cvprep_backend_url: str = Field("http://localhost:9090", alias="CVPREP_BACKEND_URL")
    cvprep_jwt_secret: str = Field(..., alias="CVPREP_JWT_SECRET")
    cvprep_supabase_url: str = Field(..., alias="CVPREP_SUPABASE_URL")
    cvprep_supabase_key: str = Field(..., alias="CVPREP_SUPABASE_KEY")

    # StepMode Backend
    stepmode_backend_url: str = Field("http://localhost:3009", alias="STEPMODE_BACKEND_URL")
    stepmode_jwt_secret: str = Field(..., alias="STEPMODE_JWT_SECRET")
    stepmode_supabase_url: str = Field(..., alias="STEPMODE_SUPABASE_URL")
    stepmode_supabase_key: str = Field(..., alias="STEPMODE_SUPABASE_KEY")

    # Server
    host: str = Field("0.0.0.0", alias="HOST")
    port: int = Field(8000, alias="PORT")
    debug: bool = Field(False, alias="DEBUG")

    # Agent settings
    openai_model: str = "gpt-4o-mini"
    openai_temperature: float = 0.7
    max_conversation_messages: int = 20
    conversation_ttl_seconds: int = 3600  # 1 hour

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()

"""Конфигурация бота"""
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    """Настройки приложения"""
    bot_token: str = Field(..., env="BOT_TOKEN")
    database_path: str = Field(default="retro.db", env="DATABASE_PATH")
    system_admin_id: Optional[int] = Field(default=None, env="SYSTEM_ADMIN_ID")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
    
    def is_system_admin(self, telegram_id: int) -> bool:
        """Проверить, является ли пользователь системным администратором"""
        if self.system_admin_id is None:
            return False
        return self.system_admin_id == telegram_id


settings = Settings()


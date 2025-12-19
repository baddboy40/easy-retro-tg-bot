"""Конфигурация бота"""
from pydantic_settings import BaseSettings
from pydantic import Field, field_validator
from typing import Optional, Union


class Settings(BaseSettings):
    """Настройки приложения"""
    bot_token: str = Field(..., env="BOT_TOKEN")
    database_path: str = Field(default="retro.db", env="DATABASE_PATH")
    system_admin_id: Optional[int] = Field(default=None, env="SYSTEM_ADMIN_ID")
    
    @field_validator('system_admin_id', mode='before')
    @classmethod
    def parse_system_admin_id(cls, v: Union[str, int, None]) -> Optional[int]:
        """Преобразует пустую строку в None для system_admin_id"""
        if v is None or v == '' or (isinstance(v, str) and v.strip() == ''):
            return None
        if isinstance(v, str):
            try:
                return int(v)
            except ValueError:
                return None
        return v
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
    
    def is_system_admin(self, telegram_id: int) -> bool:
        """Проверить, является ли пользователь системным администратором"""
        if self.system_admin_id is None:
            return False
        return self.system_admin_id == telegram_id


settings = Settings()


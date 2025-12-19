"""Модели данных для ретроспектив"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class User:
    """Пользователь"""
    id: Optional[int]
    telegram_id: int
    username: Optional[str]
    full_name: str
    created_at: datetime


@dataclass
class Team:
    """Команда"""
    id: Optional[int]
    name: str
    admin_id: int
    created_at: datetime


@dataclass
class TeamMember:
    """Участник команды"""
    team_id: int
    user_id: int
    joined_at: datetime


@dataclass
class Retrospective:
    """Ретроспектива"""
    id: Optional[int]
    team_id: int
    name: str
    status: str  # 'active', 'closed'
    created_at: datetime
    closed_at: Optional[datetime] = None
    timer_end_at: Optional[datetime] = None
    timer_duration_minutes: Optional[int] = None
    timer_started_at: Optional[datetime] = None


@dataclass
class Card:
    """Карточка ретроспективы"""
    id: Optional[int]
    retro_id: int
    user_id: int
    category: str  # 'good', 'bad', 'action'
    text: str
    votes: int
    is_anonymous: bool = False
    created_at: datetime = None


@dataclass
class Vote:
    """Голос за карточку"""
    card_id: int
    user_id: int


@dataclass
class TeamInvite:
    """Пригласительная ссылка команды"""
    id: Optional[int]
    team_id: int
    invite_code: str
    created_by: int
    created_at: datetime
    expires_at: Optional[datetime] = None
    is_active: bool = True


@dataclass
class RetroMember:
    """Участник ретроспективы"""
    retro_id: int
    user_id: int
    joined_at: datetime


@dataclass
class RetroInvite:
    """Пригласительная ссылка ретроспективы"""
    id: Optional[int]
    retro_id: int
    invite_code: str
    created_by: int
    created_at: datetime
    expires_at: Optional[datetime] = None
    is_active: bool = True


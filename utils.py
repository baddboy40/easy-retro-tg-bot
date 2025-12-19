"""Вспомогательные функции"""
from typing import List, Optional
from datetime import datetime, timedelta
from models import Card, User


def format_cards_by_category(cards: List[Card], users_dict: dict) -> str:
    """Форматировать карточки по категориям"""
    categories = {
        "good": "✅ Что прошло хорошо",
        "bad": "⚠️ Что можно улучшить",
        "action": "🎯 Действия"
    }
    
    result = []
    for category_key, category_name in categories.items():
        category_cards = [c for c in cards if c.category == category_key]
        if category_cards:
            result.append(f"\n{category_name}")
            for i, card in enumerate(category_cards, 1):
                votes_text = f"👍 {card.votes}" if card.votes > 0 else ""
                anonymous_text = "🔒 Анонимно" if card.is_anonymous else ""
                result.append(f"{i}. {card.text} {votes_text} {anonymous_text}")
                if not card.is_anonymous:
                    user = users_dict.get(card.user_id)
                    user_name = user.full_name if user else "Неизвестный"
                    result.append(f"   👤 {user_name}")
    
    return "\n".join(result) if result else "Карточек пока нет"


def format_retrospective_summary(cards: List[Card], users_dict: dict) -> str:
    """Форматировать сводку ретроспективы"""
    text = "📊 Результаты ретроспективы\n\n"
    text += format_cards_by_category(cards, users_dict)
    
    # Топ карточек по голосам
    top_cards = sorted(cards, key=lambda x: x.votes, reverse=True)[:5]
    if top_cards and any(c.votes > 0 for c in top_cards):
        text += "\n\n🏆 Топ карточек:"
        for i, card in enumerate(top_cards, 1):
            if card.votes > 0:
                anonymous_text = "🔒 Анонимно" if card.is_anonymous else ""
                if card.is_anonymous:
                    text += f"\n{i}. {card.text} (👍 {card.votes}) {anonymous_text}"
                else:
                    user = users_dict.get(card.user_id)
                    user_name = user.full_name if user else "Неизвестный"
                    text += f"\n{i}. {card.text} (👍 {card.votes}) - {user_name}"
    
    return text


def format_timer_remaining(timer_end_at: Optional[datetime], timer_started_at: Optional[datetime] = None, timer_duration_minutes: Optional[int] = None) -> str:
    """Форматировать оставшееся время таймера"""
    # Если таймер не запущен, показываем информацию о длительности
    if timer_started_at is None and timer_duration_minutes:
        return f"⏱️ Таймер установлен на {timer_duration_minutes} мин. (не запущен)"
    
    if not timer_end_at:
        return ""
    
    now = datetime.now()
    if now >= timer_end_at:
        return "⏱️ Время истекло"
    
    remaining = timer_end_at - now
    hours = remaining.seconds // 3600
    minutes = (remaining.seconds % 3600) // 60
    seconds = remaining.seconds % 60
    
    if remaining.days > 0:
        return f"⏱️ Осталось: {remaining.days} дн. {hours:02d}:{minutes:02d}:{seconds:02d}"
    elif hours > 0:
        return f"⏱️ Осталось: {hours:02d}:{minutes:02d}:{seconds:02d}"
    else:
        return f"⏱️ Осталось: {minutes:02d}:{seconds:02d}"


def is_timer_expired(timer_end_at: Optional[datetime], timer_started_at: Optional[datetime] = None) -> bool:
    """Проверить, истек ли таймер"""
    # Если таймер не запущен, он не истек
    if timer_started_at is None:
        return False
    if not timer_end_at:
        return False
    return datetime.now() >= timer_end_at


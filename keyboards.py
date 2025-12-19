"""Клавиатуры для бота"""
from datetime import datetime
from typing import List, Optional
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder


def get_main_menu_keyboard(is_admin: bool = False) -> InlineKeyboardMarkup:
    """Главное меню"""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="🏢 Мои команды", callback_data="teams_list"))
    if is_admin:
        builder.add(InlineKeyboardButton(text="➕ Создать команду", callback_data="team_create"))
    builder.adjust(1)
    return builder.as_markup()


def get_teams_keyboard(teams: List) -> InlineKeyboardMarkup:
    """Список команд"""
    builder = InlineKeyboardBuilder()
    for team in teams:
        builder.add(InlineKeyboardButton(
            text=f"🏢 {team.name}",
            callback_data=f"team_{team.id}"
        ))
    builder.add(InlineKeyboardButton(text="➕ Создать команду", callback_data="team_create"))
    builder.add(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))
    builder.adjust(1)
    return builder.as_markup()


def get_team_menu_keyboard(team_id: int, is_admin: bool = False) -> InlineKeyboardMarkup:
    """Меню команды"""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="📋 Мои ретроспективы",
        callback_data=f"retros_list_{team_id}"
    ))
    if is_admin:
        builder.add(InlineKeyboardButton(
            text="➕ Создать ретроспективу",
            callback_data=f"retro_create_{team_id}"
        ))
        builder.add(InlineKeyboardButton(
            text="🔗 Пригласительные ссылки",
            callback_data=f"team_invites_{team_id}"
        ))
        builder.add(InlineKeyboardButton(
            text="👥 Участники команды",
            callback_data=f"team_members_{team_id}"
        ))
        builder.add(InlineKeyboardButton(
            text="🗑️ Удалить команду",
            callback_data=f"team_delete_{team_id}"
        ))
    builder.add(InlineKeyboardButton(text="◀️ Назад", callback_data="teams_list"))
    builder.adjust(1)
    return builder.as_markup()


def get_team_invites_keyboard(team_id: int, invites: List) -> InlineKeyboardMarkup:
    """Список пригласительных ссылок команды"""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="➕ Создать новую ссылку",
        callback_data=f"invite_create_{team_id}"
    ))
    builder.add(InlineKeyboardButton(
        text="◀️ Назад",
        callback_data=f"team_{team_id}"
    ))
    builder.adjust(1)
    return builder.as_markup()


def get_retro_select_keyboard(retros: List, invite_code: str) -> InlineKeyboardMarkup:
    """Выбор ретроспективы при переходе по ссылке"""
    builder = InlineKeyboardBuilder()
    for retro in retros:
        status_icon = "✅" if retro.status == "closed" else "🔄"
        builder.add(InlineKeyboardButton(
            text=f"{status_icon} {retro.name}",
            callback_data=f"retro_join_{retro.id}_{invite_code}"
        ))
    builder.adjust(1)
    return builder.as_markup()


def get_retrospectives_keyboard(retros: List, team_id: int, is_admin: bool = False) -> InlineKeyboardMarkup:
    """Список ретроспектив"""
    builder = InlineKeyboardBuilder()
    for retro in retros:
        status_icon = "✅" if retro.status == "closed" else "🔄"
        builder.add(InlineKeyboardButton(
            text=f"{status_icon} {retro.name}",
            callback_data=f"retro_{retro.id}"
        ))
    if is_admin:
        builder.add(InlineKeyboardButton(
            text="➕ Создать ретроспективу",
            callback_data=f"retro_create_{team_id}"
        ))
    builder.add(InlineKeyboardButton(text="◀️ Назад", callback_data=f"team_{team_id}"))
    builder.adjust(1)
    return builder.as_markup()


def get_retrospective_menu_keyboard(retro_id: int, team_id: int, is_active: bool, is_admin: bool = False, timer_duration_minutes: Optional[int] = None, timer_started_at: Optional[datetime] = None) -> InlineKeyboardMarkup:
    """Меню ретроспективы"""
    builder = InlineKeyboardBuilder()
    if is_active:
        builder.add(InlineKeyboardButton(
            text="📋 Карточки: Что прошло хорошо",
            callback_data=f"cards_good_{retro_id}"
        ))
        builder.add(InlineKeyboardButton(
            text="📋 Карточки: Что можно улучшить",
            callback_data=f"cards_bad_{retro_id}"
        ))
        builder.add(InlineKeyboardButton(
            text="📋 Карточки: Действия",
            callback_data=f"cards_action_{retro_id}"
        ))
        builder.add(InlineKeyboardButton(
            text="➕ Добавить карточку",
            callback_data=f"card_add_{retro_id}"
        ))
        builder.add(InlineKeyboardButton(
            text="📊 Просмотр результатов",
            callback_data=f"retro_view_{retro_id}"
        ))
        if is_admin:
            builder.add(InlineKeyboardButton(
                text="🔗 Пригласить участников",
                callback_data=f"retro_invite_{retro_id}"
            ))
            # Показываем кнопку "Запустить таймер" только если таймер установлен, но не запущен
            if timer_duration_minutes and not timer_started_at:
                builder.add(InlineKeyboardButton(
                    text="⏱️ Запустить таймер",
                    callback_data=f"retro_timer_start_{retro_id}"
                ))
            builder.add(InlineKeyboardButton(
                text="🔒 Закрыть ретроспективу",
                callback_data=f"retro_close_{retro_id}"
            ))
    else:
        builder.add(InlineKeyboardButton(
            text="📊 Просмотр результатов",
            callback_data=f"retro_view_{retro_id}"
        ))
    builder.add(InlineKeyboardButton(text="◀️ Назад", callback_data=f"retros_list_{team_id}"))
    builder.adjust(1)
    return builder.as_markup()


def get_card_category_keyboard(retro_id: int) -> InlineKeyboardMarkup:
    """Выбор категории карточки"""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="✅ Что прошло хорошо",
        callback_data=f"card_category_good_{retro_id}"
    ))
    builder.add(InlineKeyboardButton(
        text="⚠️ Что можно улучшить",
        callback_data=f"card_category_bad_{retro_id}"
    ))
    builder.add(InlineKeyboardButton(
        text="🎯 Действия",
        callback_data=f"card_category_action_{retro_id}"
    ))
    builder.add(InlineKeyboardButton(text="◀️ Отмена", callback_data=f"retro_{retro_id}"))
    builder.adjust(1)
    return builder.as_markup()


def get_back_to_retro_keyboard(retro_id: int) -> InlineKeyboardMarkup:
    """Кнопка назад к ретроспективе"""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="◀️ Назад", callback_data=f"retro_{retro_id}"))
    return builder.as_markup()


def get_team_delete_confirm_keyboard(team_id: int) -> InlineKeyboardMarkup:
    """Подтверждение удаления команды"""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="✅ Да, удалить",
        callback_data=f"team_delete_confirm_{team_id}"
    ))
    builder.add(InlineKeyboardButton(
        text="❌ Отмена",
        callback_data=f"team_{team_id}"
    ))
    builder.adjust(1)
    return builder.as_markup()


"""Обработчики команд для работы с карточками"""
import logging
from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database import db
from keyboards import (
    get_card_category_keyboard,
    get_retrospective_menu_keyboard
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)  # Устанавливаем уровень DEBUG для этого модуля

router = Router()


class CardAddStates(StatesGroup):
    waiting_for_text = State()
    waiting_for_anonymous = State()


@router.callback_query(F.data.startswith("card_add_"))
async def callback_card_add_start(callback: CallbackQuery, state: FSMContext):
    """Начало добавления карточки"""
    print(f"[DEBUG] callback_card_add_start called: data={callback.data}, user={callback.from_user.id}")
    logger.info(f"callback_card_add_start called: data={callback.data}, user={callback.from_user.id}")
    retro_id = int(callback.data.split("_")[2])
    
    retro = await db.get_retrospective(retro_id)
    if not retro:
        await callback.answer("Ретроспектива не найдена", show_alert=True)
        return
    
    if retro.status != "active":
        await callback.answer("Нельзя добавлять карточки в закрытую ретроспективу", show_alert=True)
        return
    
    # Проверяем таймер (только если он запущен)
    from utils import is_timer_expired
    if is_timer_expired(retro.timer_end_at, retro.timer_started_at):
        await callback.answer("⏱️ Время для подачи ответов истекло", show_alert=True)
        return
    
    # Если таймер установлен, но не запущен, предупреждаем
    if retro.timer_duration_minutes and not retro.timer_started_at:
        await callback.answer("⏱️ Таймер не запущен. Обратитесь к администратору.", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    is_retro_member = await db.is_retro_member(retro_id, user.id)
    if not is_retro_member:
        await callback.answer("Вы не являетесь участником этой ретроспективы", show_alert=True)
        return
    
    await state.update_data(retro_id=retro_id)
    # Не устанавливаем состояние здесь, оно будет установлено при выборе категории
    await callback.message.edit_text(
        "➕ Добавление карточки\n\nВыберите категорию:",
        reply_markup=get_card_category_keyboard(retro_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("card_category_"))
async def callback_card_category_select(callback: CallbackQuery, state: FSMContext):
    """Выбор категории карточки"""
    print(f"[DEBUG] callback_card_category_select called: data={callback.data}, user={callback.from_user.id}")
    logger.info(f"callback_card_category_select called: data={callback.data}, user={callback.from_user.id}")
    parts = callback.data.split("_")
    category = parts[2]  # good, bad, action
    retro_id = int(parts[3])
    
    category_names = {
        "good": "✅ Что прошло хорошо",
        "bad": "⚠️ Что можно улучшить",
        "action": "🎯 Действия"
    }
    
    # Сохраняем данные и устанавливаем состояние
    await state.update_data(retro_id=retro_id, category=category)
    await state.set_state(CardAddStates.waiting_for_text)
    
    # Проверяем, что состояние установлено
    current_state = await state.get_state()
    state_data = await state.get_data()
    logger.info(f"State set for user {callback.from_user.id}: retro_id={retro_id}, category={category}, current_state={current_state}, state_data={state_data}")
    print(f"[DEBUG] State set for user {callback.from_user.id}: retro_id={retro_id}, category={category}, current_state={current_state}, state_data={state_data}")
    
    # Отправляем новое сообщение вместо редактирования, чтобы убедиться, что состояние сохранилось
    await callback.message.answer(
        f"➕ Добавление карточки\n\n"
        f"Категория: {category_names.get(category, category)}\n\n"
        f"Введите текст карточки:"
    )
    await callback.answer()


@router.message(CardAddStates.waiting_for_text)
async def process_card_text(message: Message, state: FSMContext):
    """Обработка текста карточки"""
    print(f"[DEBUG] process_card_text called for user {message.from_user.id}, text={message.text[:50] if message.text else 'None'}")
    current_state = await state.get_state()
    logger.info(f"process_card_text called for user {message.from_user.id}, state={current_state}, text={message.text[:50] if message.text else 'None'}")
    print(f"[DEBUG] process_card_text state={current_state}")
    
    # Проверяем, что сообщение содержит текст
    if not message.text:
        logger.info("Message has no text, skipping")
        return
    
    # Проверяем, что сообщение не является командой
    if message.text.startswith("/"):
        logger.info("Message is a command, skipping")
        return
    
    data = await state.get_data()
    retro_id = data.get("retro_id")
    category = data.get("category")
    
    logger.info(f"FSM data for user {message.from_user.id}: retro_id={retro_id}, category={category}, all_data={data}")
    
    if not retro_id or not category:
        # Очищаем состояние, если данные не найдены
        logger.warning(f"Missing FSM data for user {message.from_user.id}")
        await state.clear()
        await message.answer("❌ Ошибка: данные карточки не найдены. Начните добавление карточки заново.")
        return
    
    card_text = message.text.strip()
    
    if len(card_text) < 3:
        await message.answer("❌ Текст карточки должен содержать минимум 3 символа. Попробуйте еще раз:")
        return
    
    if len(card_text) > 500:
        await message.answer("❌ Текст карточки слишком длинный (максимум 500 символов). Попробуйте еще раз:")
        return
    
    retro = await db.get_retrospective(retro_id)
    if not retro or retro.status != "active":
        await message.answer("❌ Ретроспектива не найдена или закрыта")
        await state.clear()
        return
    
    # Проверяем таймер (только если он запущен)
    from utils import is_timer_expired
    if is_timer_expired(retro.timer_end_at, retro.timer_started_at):
        await message.answer("⏱️ Время для подачи ответов истекло")
        await state.clear()
        return
    
    # Если таймер установлен, но не запущен, предупреждаем
    if retro.timer_duration_minutes and not retro.timer_started_at:
        await message.answer("⏱️ Таймер не запущен. Обратитесь к администратору.")
        await state.clear()
        return
    
    user = await db.get_user(message.from_user.id)
    if not user:
        await message.answer("❌ Ошибка: пользователь не найден")
        await state.clear()
        return
    
    # Сохраняем текст карточки и переходим к выбору анонимности
    await state.update_data(card_text=card_text)
    await state.set_state(CardAddStates.waiting_for_anonymous)
    
    from aiogram.types import InlineKeyboardButton
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="👤 Обычная карточка",
        callback_data="card_anonymous_false"
    ))
    builder.add(InlineKeyboardButton(
        text="🔒 Анонимная карточка",
        callback_data="card_anonymous_true"
    ))
    builder.adjust(1)
    
    await message.answer(
        f"📝 Текст карточки:\n{card_text}\n\n"
        f"Выберите тип карточки:",
        reply_markup=builder.as_markup()
    )


@router.callback_query(F.data.startswith("card_anonymous_"))
async def callback_card_anonymous_select(callback: CallbackQuery, state: FSMContext):
    """Выбор анонимности карточки"""
    is_anonymous = callback.data.split("_")[2] == "true"
    
    data = await state.get_data()
    retro_id = data.get("retro_id")
    category = data.get("category")
    card_text = data.get("card_text")
    
    if not retro_id or not category or not card_text:
        await callback.answer("❌ Ошибка: данные карточки не найдены", show_alert=True)
        await state.clear()
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Ошибка: пользователь не найден", show_alert=True)
        await state.clear()
        return
    
    card = await db.create_card(retro_id, user.id, category, card_text, is_anonymous=is_anonymous)
    
    category_names = {
        "good": "✅ Что прошло хорошо",
        "bad": "⚠️ Что можно улучшить",
        "action": "🎯 Действия"
    }
    
    anonymous_text = " (анонимно)" if is_anonymous else ""
    
    await callback.message.edit_text(
        f"✅ Карточка добавлена в категорию {category_names.get(category, category)}{anonymous_text}!\n\n"
        f"{card_text}"
    )
    await callback.answer()
    await state.clear()


async def _show_cards_list(callback: CallbackQuery, category: str, retro_id: int):
    """Вспомогательная функция для отображения списка карточек"""
    retro = await db.get_retrospective(retro_id)
    if not retro:
        await callback.answer("Ретроспектива не найдена", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    is_retro_member = await db.is_retro_member(retro_id, user.id)
    if not is_retro_member:
        await callback.answer("Вы не являетесь участником этой ретроспективы", show_alert=True)
        return
    
    cards = await db.get_retrospective_cards(retro_id, category)
    
    category_names = {
        "good": "✅ Что прошло хорошо",
        "bad": "⚠️ Что можно улучшить",
        "action": "🎯 Действия"
    }
    
    if not cards:
        text = f"{category_names.get(category, category)}\n\nКарточек пока нет."
    else:
        text = f"{category_names.get(category, category)}\n\n"
        for i, card in enumerate(cards, 1):
            vote_icon = "❤️" if await db.has_user_voted(card.id, user.id) else "🤍"
            text += f"{i}. {vote_icon} ({card.votes}) {card.text}\n"
    
    # Создаем клавиатуру с карточками
    if cards:
        from aiogram.types import InlineKeyboardButton
        from aiogram.utils.keyboard import InlineKeyboardBuilder
        
        builder = InlineKeyboardBuilder()
        for card in cards:
            has_voted = await db.has_user_voted(card.id, user.id)
            vote_icon = "❤️" if has_voted else "🤍"
            builder.add(InlineKeyboardButton(
                text=f"{vote_icon} ({card.votes}) {card.text[:30]}...",
                callback_data=f"card_vote_{card.id}"
            ))
        builder.add(InlineKeyboardButton(
            text="◀️ Назад",
            callback_data=f"retro_{retro_id}"
        ))
        builder.adjust(1)
        
        await callback.message.edit_text(
            text,
            reply_markup=builder.as_markup()
        )
    else:
        from keyboards import get_back_to_retro_keyboard
        await callback.message.edit_text(
            text,
            reply_markup=get_back_to_retro_keyboard(retro_id)
        )


@router.callback_query(F.data.startswith("cards_"))
async def callback_cards_list(callback: CallbackQuery):
    """Список карточек по категории"""
    parts = callback.data.split("_")
    category = parts[1]  # good, bad, action
    retro_id = int(parts[2])
    
    await _show_cards_list(callback, category, retro_id)
    await callback.answer()


@router.callback_query(F.data.startswith("card_vote_"))
async def callback_card_vote(callback: CallbackQuery):
    """Голосование за карточку"""
    card_id = int(callback.data.split("_")[2])
    
    card_info = await db.get_card_info(card_id)
    if not card_info:
        await callback.answer("Карточка не найдена", show_alert=True)
        return
    
    retro_id = card_info["retro_id"]
    category = card_info["category"]
    
    retro = await db.get_retrospective(retro_id)
    if not retro:
        await callback.answer("Ретроспектива не найдена", show_alert=True)
        return
    
    if retro.status != "active":
        await callback.answer("Нельзя голосовать в закрытой ретроспективе", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    is_retro_member = await db.is_retro_member(retro_id, user.id)
    if not is_retro_member:
        await callback.answer("Вы не являетесь участником этой ретроспективы", show_alert=True)
        return
    
    voted = await db.vote_card(card_id, user.id)
    
    if voted:
        await callback.answer("👍 Голос добавлен")
    else:
        await callback.answer("👎 Голос удален")
    
    # Обновляем список карточек
    await _show_cards_list(callback, category, retro_id)


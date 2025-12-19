"""Обработчики команд для работы с ретроспективами"""
from datetime import datetime, timedelta
from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.exceptions import TelegramBadRequest
from database import db
from keyboards import (
    get_retrospectives_keyboard,
    get_retrospective_menu_keyboard,
    get_card_category_keyboard
)
from aiogram.types import InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from utils import format_retrospective_summary

router = Router()


class RetroCreateStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_timer = State()


@router.callback_query(F.data.startswith("retros_list_"))
async def callback_retros_list(callback: CallbackQuery):
    """Список ретроспектив команды, в которых участвует пользователь"""
    team_id = int(callback.data.split("_")[2])
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    is_member = await db.is_team_member(team_id, user.id)
    if not is_member:
        await callback.answer("Вы не являетесь участником этой команды", show_alert=True)
        return
    
    # Получаем только ретроспективы, в которых участвует пользователь
    retros = await db.get_user_retrospectives(user.id, team_id)
    
    team = await db.get_team(team_id)
    is_admin = team and team.admin_id == user.id
    
    if not retros:
        text = "📋 У вас пока нет ретроспектив в этой команде.\n\nПопросите администратора создать ретроспективу и прислать вам пригласительную ссылку."
    else:
        active_count = sum(1 for r in retros if r.status == "active")
        text = f"📋 Мои ретроспективы\n\nАктивных: {active_count}\nВсего: {len(retros)}"
    
    await callback.message.edit_text(
        text,
        reply_markup=get_retrospectives_keyboard(retros, team_id, is_admin)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("retro_create_"))
async def callback_retro_create_start(callback: CallbackQuery, state: FSMContext):
    """Начало создания ретроспективы (только для администратора)"""
    team_id = int(callback.data.split("_")[2])
    
    team = await db.get_team(team_id)
    if not team:
        await callback.answer("Команда не найдена", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    # Только администратор может создавать ретроспективы
    if team.admin_id != user.id:
        await callback.answer("Только администратор команды может создавать ретроспективы", show_alert=True)
        return
    
    await state.update_data(team_id=team_id)
    await callback.message.edit_text(
        "➕ Создание ретроспективы\n\nВведите название ретроспективы:"
    )
    await state.set_state(RetroCreateStates.waiting_for_name)
    await callback.answer()


@router.message(RetroCreateStates.waiting_for_name)
async def process_retro_name(message: Message, state: FSMContext):
    """Обработка названия ретроспективы"""
    retro_name = message.text.strip()
    
    if len(retro_name) < 2:
        await message.answer("❌ Название ретроспективы должно содержать минимум 2 символа. Попробуйте еще раз:")
        return
    
    if len(retro_name) > 100:
        await message.answer("❌ Название ретроспективы слишком длинное (максимум 100 символов). Попробуйте еще раз:")
        return
    
    data = await state.get_data()
    team_id = data.get("team_id")
    
    if not team_id:
        await message.answer("❌ Ошибка: команда не найдена")
        await state.clear()
        return
    
    user = await db.get_user(message.from_user.id)
    if not user:
        await message.answer("❌ Ошибка: пользователь не найден")
        await state.clear()
        return
    
    team = await db.get_team(team_id)
    if not team or team.admin_id != user.id:
        await message.answer("❌ Только администратор команды может создавать ретроспективы")
        await state.clear()
        return
    
    # Сохраняем название и переходим к выбору таймера
    await state.update_data(retro_name=retro_name)
    await state.set_state(RetroCreateStates.waiting_for_timer)
    
    from aiogram.types import InlineKeyboardButton
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="⏱️ 1 минута",
        callback_data="retro_timer_1"
    ))
    builder.add(InlineKeyboardButton(
        text="⏱️ 3 минуты",
        callback_data="retro_timer_3"
    ))
    builder.add(InlineKeyboardButton(
        text="⏱️ 5 минут",
        callback_data="retro_timer_5"
    ))
    builder.add(InlineKeyboardButton(
        text="⏱️ 10 минут",
        callback_data="retro_timer_10"
    ))
    builder.add(InlineKeyboardButton(
        text="❌ Без таймера",
        callback_data="retro_timer_none"
    ))
    builder.adjust(2)
    
    await message.answer(
        f"📝 Название ретроспективы: {retro_name}\n\n"
        f"Установите таймер для подачи ответов:",
        reply_markup=builder.as_markup()
    )


@router.callback_query(F.data.startswith("retro_timer_start_"))
async def callback_retro_timer_start(callback: CallbackQuery):
    """Запустить таймер ретроспективы"""
    retro_id = int(callback.data.split("_")[3])
    
    retro = await db.get_retrospective(retro_id)
    if not retro:
        await callback.answer("Ретроспектива не найдена", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    team = await db.get_team(retro.team_id)
    if not team or team.admin_id != user.id:
        await callback.answer("Только администратор команды может запустить таймер", show_alert=True)
        return
    
    if not retro.timer_duration_minutes:
        await callback.answer("Таймер не установлен для этой ретроспективы", show_alert=True)
        return
    
    if retro.timer_started_at:
        await callback.answer("Таймер уже запущен", show_alert=True)
        return
    
    success = await db.start_retrospective_timer(retro_id)
    if success:
        # Обновляем данные ретроспективы
        retro = await db.get_retrospective(retro_id)
        from utils import format_timer_remaining
        timer_text = format_timer_remaining(retro.timer_end_at, retro.timer_started_at, retro.timer_duration_minutes)
        
        team = await db.get_team(retro.team_id)
        is_admin = team and team.admin_id == user.id
        
        await callback.message.edit_text(
            f"✅ Таймер запущен!\n\n"
            f"{timer_text}\n\n"
            f"Теперь участники могут добавлять карточки до истечения времени."
        )
        
        await callback.message.answer(
            "Меню ретроспективы:",
            reply_markup=get_retrospective_menu_keyboard(retro.id, retro.team_id, True, is_admin, retro.timer_duration_minutes, retro.timer_started_at)
        )
        await callback.answer("Таймер запущен!")
    else:
        await callback.answer("Ошибка при запуске таймера", show_alert=True)


@router.callback_query(F.data.regexp(r"^retro_timer_(none|\d+)$"))
async def callback_retro_timer_select(callback: CallbackQuery, state: FSMContext):
    """Выбор таймера для ретроспективы"""
    timer_option = callback.data.split("_")[2]
    
    data = await state.get_data()
    team_id = data.get("team_id")
    retro_name = data.get("retro_name")
    
    if not team_id or not retro_name:
        await callback.answer("❌ Ошибка: данные ретроспективы не найдены", show_alert=True)
        await state.clear()
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Ошибка: пользователь не найден", show_alert=True)
        await state.clear()
        return
    
    team = await db.get_team(team_id)
    if not team or team.admin_id != user.id:
        await callback.answer("❌ Только администратор команды может создавать ретроспективы", show_alert=True)
        await state.clear()
        return
    
    # Сохраняем длительность таймера (не запускаем его)
    timer_duration_minutes = None
    if timer_option != "none":
        timer_duration_minutes = int(timer_option)
    
    retro = await db.create_retrospective(team_id, retro_name, timer_duration_minutes=timer_duration_minutes)
    
    # Администратор автоматически добавляется в ретроспективу
    await db.add_retro_member(retro.id, user.id)
    
    timer_text = ""
    if timer_duration_minutes:
        timer_text = f"\n\n⏱️ Таймер установлен на {timer_duration_minutes} минут (не запущен). Запустите таймер в меню ретроспективы."
    
    await callback.message.edit_text(
        f"✅ Ретроспектива {retro.name} успешно создана!{timer_text}\n\n"
        "Теперь вы можете добавлять карточки.\n\n"
        "Отправьте пригласительную ссылку команды участникам, чтобы они могли присоединиться к ретроспективе."
    )
    
    await callback.message.answer(
        "Меню ретроспективы:",
        reply_markup=get_retrospective_menu_keyboard(retro.id, team_id, True, True, retro.timer_duration_minutes, retro.timer_started_at)
    )
    await callback.answer()
    await state.clear()


@router.callback_query(F.data.regexp(r"^retro_\d+$"))
async def callback_retro_menu(callback: CallbackQuery):
    """Меню ретроспективы"""
    retro_id = int(callback.data.split("_")[1])
    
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
    
    is_active = retro.status == "active"
    status_text = "🔄 Активна" if is_active else "✅ Закрыта"
    
    team = await db.get_team(retro.team_id)
    is_admin = team and team.admin_id == user.id
    
    from utils import format_timer_remaining
    timer_text = format_timer_remaining(retro.timer_end_at, retro.timer_started_at, retro.timer_duration_minutes)
    timer_display = f"\n{timer_text}" if timer_text else ""
    
    text = (
        f"📋 {retro.name}\n\n"
        f"Статус: {status_text}\n"
        f"Создана: {retro.created_at.strftime('%d.%m.%Y %H:%M')}{timer_display}\n\n"
        f"Выберите действие:"
    )
    
    await callback.message.edit_text(
        text,
        reply_markup=get_retrospective_menu_keyboard(retro.id, retro.team_id, is_active, is_admin, retro.timer_duration_minutes, retro.timer_started_at)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("retro_view_"))
async def callback_retro_view(callback: CallbackQuery):
    """Просмотр результатов ретроспективы"""
    retro_id = int(callback.data.split("_")[2])
    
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
    
    cards = await db.get_retrospective_cards(retro_id)
    
    # Получаем информацию о пользователях
    user_ids = set(card.user_id for card in cards)
    users_dict = {}
    for uid in user_ids:
        user = await db.get_user_by_id(uid)
        if user:
            users_dict[uid] = user
    
    text = format_retrospective_summary(cards, users_dict)
    
    team = await db.get_team(retro.team_id)
    is_admin = team and team.admin_id == user.id
    
    try:
        await callback.message.edit_text(
            text,
            reply_markup=get_retrospective_menu_keyboard(retro.id, retro.team_id, retro.status == "active", is_admin, retro.timer_duration_minutes, retro.timer_started_at)
        )
    except TelegramBadRequest as e:
        # Игнорируем ошибку, если сообщение не изменилось
        if "message is not modified" not in str(e).lower():
            raise
    await callback.answer()


@router.callback_query(F.data.startswith("retro_close_"))
async def callback_retro_close(callback: CallbackQuery):
    """Закрытие ретроспективы"""
    retro_id = int(callback.data.split("_")[2])
    
    retro = await db.get_retrospective(retro_id)
    if not retro:
        await callback.answer("Ретроспектива не найдена", show_alert=True)
        return
    
    if retro.status == "closed":
        await callback.answer("Ретроспектива уже закрыта", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    team = await db.get_team(retro.team_id)
    if not team or team.admin_id != user.id:
        await callback.answer("Только администратор команды может закрыть ретроспективу", show_alert=True)
        return
    
    await db.close_retrospective(retro_id)
    
    # Обновляем ретроспективу после закрытия
    retro = await db.get_retrospective(retro_id)
    if not retro:
        await callback.answer("Ошибка при закрытии ретроспективы", show_alert=True)
        return
    
    is_active = retro.status == "active"
    status_text = "🔄 Активна" if is_active else "✅ Закрыта"
    
    text = (
        f"📋 {retro.name}\n\n"
        f"Статус: {status_text}\n"
        f"Создана: {retro.created_at.strftime('%d.%m.%Y %H:%M')}\n\n"
        f"Выберите действие:"
    )
    
    await callback.message.edit_text(
        text,
        reply_markup=get_retrospective_menu_keyboard(retro.id, retro.team_id, is_active, True, retro.timer_duration_minutes, retro.timer_started_at)
    )
    await callback.answer("✅ Ретроспектива закрыта", show_alert=True)


@router.callback_query(F.data.startswith("retro_invite_"))
async def callback_retro_invite(callback: CallbackQuery):
    """Создание пригласительной ссылки для ретроспективы"""
    retro_id = int(callback.data.split("_")[2])
    
    retro = await db.get_retrospective(retro_id)
    if not retro:
        await callback.answer("Ретроспектива не найдена", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    team = await db.get_team(retro.team_id)
    if not team or team.admin_id != user.id:
        await callback.answer("Только администратор команды может создавать пригласительные ссылки", show_alert=True)
        return
    
    if retro.status != "active":
        await callback.answer("Нельзя создавать пригласительные ссылки для закрытой ретроспективы", show_alert=True)
        return
    
    invite = await db.create_retro_invite(retro_id, user.id)
    
    bot_username = (await callback.bot.get_me()).username
    invite_link = f"https://t.me/{bot_username}?start=retro_{invite.invite_code}"
    
    text = (
        f"🔗 Пригласительная ссылка для ретроспективы {retro.name}\n\n"
        f"Отправьте эту ссылку участникам:\n\n"
        f"<a href=\"{invite_link}\">{invite_link}</a>\n\n"
        f"Ссылка действительна до {invite.expires_at.strftime('%d.%m.%Y')}\n\n"
        f"При переходе по ссылке пользователь автоматически:\n"
        f"• Присоединится к команде (если его там нет)\n"
        f"• Присоединится к ретроспективе"
    )
    
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="📋 Копировать ссылку",
        callback_data=f"retro_copy_link_{invite.invite_code}"
    ))
    builder.add(InlineKeyboardButton(
        text="◀️ Назад",
        callback_data=f"retro_{retro_id}"
    ))
    builder.adjust(1)
    
    await callback.message.edit_text(
        text,
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("retro_copy_link_"))
async def callback_retro_copy_link(callback: CallbackQuery):
    """Копирование ссылки ретроспективы"""
    invite_code = callback.data.split("_")[3]
    
    invite = await db.get_retro_invite(invite_code)
    if not invite:
        await callback.answer("Ссылка не найдена", show_alert=True)
        return
    
    retro = await db.get_retrospective(invite.retro_id)
    if not retro:
        await callback.answer("Ретроспектива не найдена", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    team = await db.get_team(retro.team_id)
    if not team or team.admin_id != user.id:
        await callback.answer("Только администратор может копировать ссылку", show_alert=True)
        return
    
    bot_username = (await callback.bot.get_me()).username
    invite_link = f"https://t.me/{bot_username}?start=retro_{invite_code}"
    
    # Отправляем ссылку отдельным сообщением для удобного копирования
    await callback.message.answer(
        f"📋 Ссылка для копирования:\n\n<code>{invite_link}</code>",
        parse_mode="HTML"
    )
    await callback.answer("✅ Ссылка отправлена отдельным сообщением")


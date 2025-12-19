"""Обработчики команд для работы с командами"""
from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database import db
from keyboards import (
    get_teams_keyboard,
    get_team_menu_keyboard,
    get_back_to_retro_keyboard,
    get_team_invites_keyboard,
    get_retro_select_keyboard,
    get_team_delete_confirm_keyboard
)

router = Router()


class TeamCreateStates(StatesGroup):
    waiting_for_name = State()


@router.callback_query(F.data == "teams_list")
async def callback_teams_list(callback: CallbackQuery):
    """Список команд пользователя"""
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    teams = await db.get_user_teams(user.id)
    is_admin = await db.is_user_admin_of_any_team(user.id)
    
    if not teams:
        if is_admin:
            text = "📋 У вас пока нет команд.\n\nСоздайте команду, чтобы начать работу!"
        else:
            text = "📋 У вас пока нет команд.\n\nПопросите администратора команды прислать вам пригласительную ссылку."
    else:
        text = f"📋 Ваши команды ({len(teams)}):\n\nВыберите команду:"
    
    await callback.message.edit_text(
        text,
        reply_markup=get_teams_keyboard(teams)
    )
    await callback.answer()


@router.callback_query(F.data == "team_create")
async def callback_team_create_start(callback: CallbackQuery, state: FSMContext):
    """Начало создания команды"""
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    # Проверяем, является ли пользователь администратором хотя бы одной команды
    is_admin = await db.is_user_admin_of_any_team(user.id)
    
    # Если пользователь не админ, проверяем, является ли он участником команд
    if not is_admin:
        teams = await db.get_user_teams(user.id)
        # Если пользователь является участником команд, но не администратором - значит был приглашен
        if teams:
            await callback.answer("Вы не можете создавать команды. Вы были приглашены в команду по ссылке.", show_alert=True)
            return
    
    await callback.message.edit_text(
        "➕ Создание команды\n\nВведите название команды:"
    )
    await state.set_state(TeamCreateStates.waiting_for_name)
    await callback.answer()


@router.message(TeamCreateStates.waiting_for_name)
async def process_team_name(message: Message, state: FSMContext):
    """Обработка названия команды"""
    team_name = message.text.strip()
    
    if len(team_name) < 2:
        await message.answer("❌ Название команды должно содержать минимум 2 символа. Попробуйте еще раз:")
        return
    
    if len(team_name) > 100:
        await message.answer("❌ Название команды слишком длинное (максимум 100 символов). Попробуйте еще раз:")
        return
    
    user = await db.get_user(message.from_user.id)
    if not user:
        await message.answer("❌ Ошибка: пользователь не найден")
        await state.clear()
        return
    
    team = await db.create_team(team_name, user.id)
    
    from aiogram.types import InlineKeyboardButton
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="🏢 Открыть команду",
        callback_data=f"team_{team.id}"
    ))
    builder.adjust(1)
    
    await message.answer(
        f"✅ Команда {team.name} успешно создана!",
        reply_markup=builder.as_markup()
    )
    await state.clear()


@router.callback_query(F.data.regexp(r"^team_\d+$"))
async def callback_team_menu(callback: CallbackQuery):
    """Меню команды"""
    team_id = int(callback.data.split("_")[1])
    
    team = await db.get_team(team_id)
    if not team:
        await callback.answer("Команда не найдена", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    is_member = await db.is_team_member(team_id, user.id)
    if not is_member:
        await callback.answer("Вы не являетесь участником этой команды", show_alert=True)
        return
    
    is_admin = team.admin_id == user.id
    
    text = (
        f"🏢 {team.name}\n\n"
    )
    if is_admin:
        text += "Вы администратор команды.\n\n"
    text += "Выберите действие:"
    
    await callback.message.edit_text(
        text,
        reply_markup=get_team_menu_keyboard(team_id, is_admin)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("team_invites_"))
async def callback_team_invites(callback: CallbackQuery):
    """Список пригласительных ссылок команды"""
    team_id = int(callback.data.split("_")[2])
    
    team = await db.get_team(team_id)
    if not team:
        await callback.answer("Команда не найдена", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user or team.admin_id != user.id:
        await callback.answer("Только администратор может управлять пригласительными ссылками", show_alert=True)
        return
    
    invites = await db.get_team_invites(team_id)
    
    if not invites:
        text = "🔗 Пригласительные ссылки\n\nУ команды пока нет активных ссылок."
    else:
        text = "🔗 Пригласительные ссылки\n\n"
        from config import settings
        bot_username = (await callback.bot.get_me()).username
        for invite in invites:
            invite_link = f"https://t.me/{bot_username}?start=invite_{invite.invite_code}"
            expires_text = ""
            if invite.expires_at:
                expires_text = f" (до {invite.expires_at.strftime('%d.%m.%Y')})"
            text += f"🔗 <a href=\"{invite_link}\">{invite_link}</a>{expires_text}\n\n"
    
    await callback.message.edit_text(
        text,
        reply_markup=get_team_invites_keyboard(team_id, invites),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("invite_create_"))
async def callback_invite_create(callback: CallbackQuery):
    """Создание новой пригласительной ссылки"""
    team_id = int(callback.data.split("_")[2])
    
    team = await db.get_team(team_id)
    if not team:
        await callback.answer("Команда не найдена", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user or team.admin_id != user.id:
        await callback.answer("Только администратор может создавать пригласительные ссылки", show_alert=True)
        return
    
    invite = await db.create_team_invite(team_id, user.id)
    
    from config import settings
    bot_username = (await callback.bot.get_me()).username
    invite_link = f"https://t.me/{bot_username}?start=invite_{invite.invite_code}"
    
    from aiogram.types import InlineKeyboardButton
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="📋 Копировать ссылку",
        callback_data=f"team_copy_link_{invite.invite_code}"
    ))
    builder.add(InlineKeyboardButton(
        text="◀️ Назад",
        callback_data=f"team_invites_{team_id}"
    ))
    builder.adjust(1)
    
    await callback.message.edit_text(
        f"✅ Пригласительная ссылка создана!\n\n"
        f"Отправьте эту ссылку участникам команды:\n\n"
        f"<a href=\"{invite_link}\">{invite_link}</a>\n\n"
        f"Ссылка действительна до {invite.expires_at.strftime('%d.%m.%Y')}",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("team_copy_link_"))
async def callback_team_copy_link(callback: CallbackQuery):
    """Копирование ссылки команды"""
    invite_code = callback.data.split("_")[3]
    
    invite = await db.get_team_invite(invite_code)
    if not invite:
        await callback.answer("Ссылка не найдена", show_alert=True)
        return
    
    team = await db.get_team(invite.team_id)
    if not team:
        await callback.answer("Команда не найдена", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user or team.admin_id != user.id:
        await callback.answer("Только администратор может копировать ссылку", show_alert=True)
        return
    
    bot_username = (await callback.bot.get_me()).username
    invite_link = f"https://t.me/{bot_username}?start=invite_{invite_code}"
    
    # Отправляем ссылку отдельным сообщением для удобного копирования
    await callback.message.answer(
        f"📋 Ссылка для копирования:\n\n<code>{invite_link}</code>",
        parse_mode="HTML"
    )
    await callback.answer("✅ Ссылка отправлена отдельным сообщением")


@router.callback_query(F.data.startswith("team_members_"))
async def callback_team_members(callback: CallbackQuery):
    """Список участников команды"""
    team_id = int(callback.data.split("_")[2])
    
    team = await db.get_team(team_id)
    if not team:
        await callback.answer("Команда не найдена", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найдена", show_alert=True)
        return
    
    is_member = await db.is_team_member(team_id, user.id)
    if not is_member:
        await callback.answer("Вы не являетесь участником этой команды", show_alert=True)
        return
    
    members = await db.get_team_members(team_id)
    
    if not members:
        text = "👥 Участники команды\n\nВ команде пока нет участников."
    else:
        text = f"👥 Участники команды ({len(members)}):\n\n"
        for i, member in enumerate(members, 1):
            admin_icon = "👑" if member.id == team.admin_id else "👤"
            username_text = f" (@{member.username})" if member.username else ""
            text += f"{i}. {admin_icon} {member.full_name}{username_text}\n"
    
    from aiogram.types import InlineKeyboardButton
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="◀️ Назад",
        callback_data=f"team_{team_id}"
    ))
    builder.adjust(1)
    
    await callback.message.edit_text(
        text,
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@router.callback_query(F.data.startswith("team_delete_confirm_"))
async def callback_team_delete_confirm(callback: CallbackQuery):
    """Подтверждение удаления команды"""
    team_id = int(callback.data.split("_")[3])
    
    team = await db.get_team(team_id)
    if not team:
        await callback.answer("Команда не найдена", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user or team.admin_id != user.id:
        await callback.answer("Только администратор может удалять команду", show_alert=True)
        return
    
    team_name = team.name
    
    # Удаляем команду
    await db.delete_team(team_id)
    
    await callback.message.edit_text(
        f"✅ Команда {team_name} успешно удалена."
    )
    await callback.answer("Команда удалена", show_alert=True)
    
    # Возвращаемся к списку команд
    await callback_teams_list(callback)


@router.callback_query(F.data.startswith("team_delete_") & ~F.data.startswith("team_delete_confirm_"))
async def callback_team_delete(callback: CallbackQuery):
    """Запрос подтверждения удаления команды"""
    team_id = int(callback.data.split("_")[2])
    
    team = await db.get_team(team_id)
    if not team:
        await callback.answer("Команда не найдена", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user or team.admin_id != user.id:
        await callback.answer("Только администратор может удалять команду", show_alert=True)
        return
    
    await callback.message.edit_text(
        f"⚠️ Вы уверены, что хотите удалить команду {team.name}?\n\n"
        f"Это действие удалит:\n"
        f"• Все ретроспективы команды\n"
        f"• Все карточки и голоса\n"
        f"• Все пригласительные ссылки\n"
        f"• Всех участников команды\n\n"
        f"Это действие нельзя отменить!",
        reply_markup=get_team_delete_confirm_keyboard(team_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("retro_join_"))
async def callback_retro_join(callback: CallbackQuery):
    """Присоединение к ретроспективе"""
    parts = callback.data.split("_")
    retro_id = int(parts[2])
    invite_code = parts[3]
    
    retro = await db.get_retrospective(retro_id)
    if not retro:
        await callback.answer("Ретроспектива не найдена", show_alert=True)
        return
    
    if retro.status != "active":
        await callback.answer("Нельзя присоединиться к закрытой ретроспективе", show_alert=True)
        return
    
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    # Проверяем, что пользователь в команде
    is_member = await db.is_team_member(retro.team_id, user.id)
    if not is_member:
        await callback.answer("Вы не являетесь участником этой команды", show_alert=True)
        return
    
    # Добавляем в ретроспективу
    await db.add_retro_member(retro_id, user.id)
    
    from keyboards import get_retrospective_menu_keyboard
    team = await db.get_team(retro.team_id)
    is_admin = team and team.admin_id == user.id
    
    await callback.message.edit_text(
        f"✅ Вы присоединились к ретроспективе {retro.name}!\n\n"
        f"Теперь вы можете добавлять карточки и голосовать.",
        reply_markup=get_retrospective_menu_keyboard(retro.id, retro.team_id, True, is_admin, retro.timer_duration_minutes, retro.timer_started_at)
    )
    await callback.answer()


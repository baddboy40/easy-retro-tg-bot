"""Обработчики команды start и главного меню"""
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from database import db
from keyboards import get_main_menu_keyboard

router = Router()


@router.message(Command("start"))
async def cmd_start(message: Message):
    """Обработчик команды /start"""
    user = await db.get_or_create_user(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        full_name=message.from_user.full_name or "Пользователь"
    )
    
    # Проверяем, есть ли параметр пригласительной ссылки
    args = message.text.split()[1:] if len(message.text.split()) > 1 else []
    
    if args and args[0].startswith("retro_"):
        # Обработка пригласительной ссылки ретроспективы
        invite_code = args[0].replace("retro_", "")
        invite = await db.get_retro_invite(invite_code)
        
        if not invite:
            await message.answer(
                "❌ Пригласительная ссылка недействительна или истекла срок действия."
            )
            return
        
        retro = await db.get_retrospective(invite.retro_id)
        if not retro:
            await message.answer("❌ Ретроспектива не найдена.")
            return
        
        if retro.status != "active":
            await message.answer("❌ Ретроспектива закрыта.")
            return
        
        team = await db.get_team(retro.team_id)
        if not team:
            await message.answer("❌ Команда не найдена.")
            return
        
        # Добавляем пользователя в команду, если еще не участник
        await db.add_team_member(retro.team_id, user.id)
        
        # Добавляем пользователя в ретроспективу
        await db.add_retro_member(invite.retro_id, user.id)
        
        from keyboards import get_retrospective_menu_keyboard
        is_admin = team.admin_id == user.id
        
        await message.answer(
            f"✅ Вы присоединились к команде {team.name} и ретроспективе {retro.name}!\n\n"
            "Теперь вы можете добавлять карточки и голосовать.",
            reply_markup=get_retrospective_menu_keyboard(retro.id, retro.team_id, True, is_admin, retro.timer_duration_minutes, retro.timer_started_at)
        )
        return
    
    if args and args[0].startswith("invite_"):
        # Обработка пригласительной ссылки команды
        invite_code = args[0].replace("invite_", "")
        invite = await db.get_team_invite(invite_code)
        
        if not invite:
            await message.answer(
                "❌ Пригласительная ссылка недействительна или истекла срок действия."
            )
            return
        
        # Добавляем пользователя в команду, если еще не участник
        await db.add_team_member(invite.team_id, user.id)
        
        # Получаем активные ретроспективы команды
        team = await db.get_team(invite.team_id)
        retros = await db.get_team_retrospectives(invite.team_id, status="active")
        
        if not retros:
            await message.answer(
                f"✅ Вы присоединились к команде {team.name}!\n\n"
                "В данный момент нет активных ретроспектив. Ожидайте, пока администратор создаст ретроспективу."
            )
            return
        
        from keyboards import get_retro_select_keyboard
        await message.answer(
            f"✅ Вы присоединились к команде {team.name}!\n\n"
            "Выберите ретроспективу, в которой хотите участвовать:",
            reply_markup=get_retro_select_keyboard(retros, invite_code)
        )
        return
    
    # Проверяем, может ли пользователь создавать команды
    # Пользователь может создавать команды, если:
    # 1. Он администратор хотя бы одной команды, ИЛИ
    # 2. Он не является участником ни одной команды (может создать первую)
    is_admin = await db.is_user_admin_of_any_team(user.id)
    teams = await db.get_user_teams(user.id)
    can_create_team = is_admin or not teams
    
    welcome_text = (
        f"👋 Привет, {user.full_name}!\n\n"
        "Я бот для проведения ретроспектив в командах разработки.\n\n"
    )
    
    if is_admin:
        welcome_text += (
            "Возможности:\n"
            "🏢 Управление командами\n"
            "📋 Создание ретроспектив\n"
            "💬 Добавление карточек\n"
            "👍 Голосование за карточки\n"
            "📊 Просмотр результатов\n\n"
        )
    elif teams:
        welcome_text += (
            "Вы можете участвовать в ретроспективах команд, в которые вас пригласили.\n\n"
        )
    else:
        welcome_text += (
            "Создайте свою первую команду или попросите администратора прислать вам пригласительную ссылку.\n\n"
        )
    
    welcome_text += "Выберите действие:"
    
    await message.answer(
        welcome_text,
        reply_markup=get_main_menu_keyboard(can_create_team)
    )


@router.callback_query(F.data == "main_menu")
async def callback_main_menu(callback: CallbackQuery):
    """Обработчик возврата в главное меню"""
    user = await db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка: пользователь не найден", show_alert=True)
        return
    
    # Проверяем, может ли пользователь создавать команды
    is_admin = await db.is_user_admin_of_any_team(user.id)
    teams = await db.get_user_teams(user.id)
    can_create_team = is_admin or not teams
    
    await callback.message.edit_text(
        "🏠 Главное меню\n\nВыберите действие:",
        reply_markup=get_main_menu_keyboard(can_create_team)
    )
    await callback.answer()


"""Работа с базой данных"""
import aiosqlite
import secrets
from datetime import datetime, timedelta
from typing import List, Optional
from models import User, Team, TeamMember, Retrospective, Card, Vote, TeamInvite, RetroMember, RetroInvite
from config import settings


class Database:
    """Класс для работы с БД"""
    
    def __init__(self, db_path: str = None):
        self.db_path = db_path or settings.database_path
    
    async def init_db(self):
        """Инициализация базы данных"""
        async with aiosqlite.connect(self.db_path) as db:
            # Таблица пользователей
            await db.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER UNIQUE NOT NULL,
                    username TEXT,
                    full_name TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Таблица команд
            await db.execute("""
                CREATE TABLE IF NOT EXISTS teams (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    admin_id INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (admin_id) REFERENCES users(id)
                )
            """)
            
            # Таблица участников команд
            await db.execute("""
                CREATE TABLE IF NOT EXISTS team_members (
                    team_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (team_id, user_id),
                    FOREIGN KEY (team_id) REFERENCES teams(id),
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            """)
            
            # Таблица ретроспектив
            await db.execute("""
                CREATE TABLE IF NOT EXISTS retrospectives (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    team_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    closed_at TIMESTAMP,
                    timer_end_at TIMESTAMP,
                    timer_duration_minutes INTEGER,
                    timer_started_at TIMESTAMP,
                    FOREIGN KEY (team_id) REFERENCES teams(id)
                )
            """)
            
            # Миграция: добавляем поля таймера, если их нет
            try:
                await db.execute("ALTER TABLE retrospectives ADD COLUMN timer_end_at TIMESTAMP")
                await db.commit()
            except aiosqlite.OperationalError:
                pass
            
            try:
                await db.execute("ALTER TABLE retrospectives ADD COLUMN timer_duration_minutes INTEGER")
                await db.commit()
            except aiosqlite.OperationalError:
                pass
            
            try:
                await db.execute("ALTER TABLE retrospectives ADD COLUMN timer_started_at TIMESTAMP")
                await db.commit()
            except aiosqlite.OperationalError:
                pass
            
            # Таблица карточек
            await db.execute("""
                CREATE TABLE IF NOT EXISTS cards (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    retro_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    text TEXT NOT NULL,
                    votes INTEGER DEFAULT 0,
                    is_anonymous INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (retro_id) REFERENCES retrospectives(id),
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            """)
            
            # Миграция: добавляем поле is_anonymous, если его нет
            try:
                await db.execute("ALTER TABLE cards ADD COLUMN is_anonymous INTEGER DEFAULT 0")
                await db.commit()
            except aiosqlite.OperationalError:
                # Колонка уже существует
                pass
            
            # Таблица голосов
            await db.execute("""
                CREATE TABLE IF NOT EXISTS votes (
                    card_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    PRIMARY KEY (card_id, user_id),
                    FOREIGN KEY (card_id) REFERENCES cards(id),
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            """)
            
            # Таблица пригласительных ссылок команд
            await db.execute("""
                CREATE TABLE IF NOT EXISTS team_invites (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    team_id INTEGER NOT NULL,
                    invite_code TEXT UNIQUE NOT NULL,
                    created_by INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP,
                    is_active INTEGER DEFAULT 1,
                    FOREIGN KEY (team_id) REFERENCES teams(id),
                    FOREIGN KEY (created_by) REFERENCES users(id)
                )
            """)
            
            # Таблица участников ретроспектив
            await db.execute("""
                CREATE TABLE IF NOT EXISTS retro_members (
                    retro_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (retro_id, user_id),
                    FOREIGN KEY (retro_id) REFERENCES retrospectives(id),
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            """)
            
            # Таблица пригласительных ссылок ретроспектив
            await db.execute("""
                CREATE TABLE IF NOT EXISTS retro_invites (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    retro_id INTEGER NOT NULL,
                    invite_code TEXT UNIQUE NOT NULL,
                    created_by INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP,
                    is_active INTEGER DEFAULT 1,
                    FOREIGN KEY (retro_id) REFERENCES retrospectives(id),
                    FOREIGN KEY (created_by) REFERENCES users(id)
                )
            """)
            
            await db.commit()
    
    # Методы для работы с пользователями
    async def get_or_create_user(self, telegram_id: int, username: Optional[str], full_name: str) -> User:
        """Получить или создать пользователя"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    return User(
                        id=row["id"],
                        telegram_id=row["telegram_id"],
                        username=row["username"],
                        full_name=row["full_name"],
                        created_at=datetime.fromisoformat(row["created_at"])
                    )
            
            # Создаем нового пользователя
            async with db.execute(
                "INSERT INTO users (telegram_id, username, full_name) VALUES (?, ?, ?)",
                (telegram_id, username, full_name)
            ) as cursor:
                await db.commit()
                user_id = cursor.lastrowid
            
            return User(
                id=user_id,
                telegram_id=telegram_id,
                username=username,
                full_name=full_name,
                created_at=datetime.now()
            )
    
    async def get_user(self, telegram_id: int) -> Optional[User]:
        """Получить пользователя по telegram_id"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    return User(
                        id=row["id"],
                        telegram_id=row["telegram_id"],
                        username=row["username"],
                        full_name=row["full_name"],
                        created_at=datetime.fromisoformat(row["created_at"])
                    )
        return None
    
    async def get_user_by_id(self, user_id: int) -> Optional[User]:
        """Получить пользователя по id"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    return User(
                        id=row["id"],
                        telegram_id=row["telegram_id"],
                        username=row["username"],
                        full_name=row["full_name"],
                        created_at=datetime.fromisoformat(row["created_at"])
                    )
        return None
    
    # Методы для работы с командами
    async def create_team(self, name: str, admin_id: int) -> Team:
        """Создать команду"""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "INSERT INTO teams (name, admin_id) VALUES (?, ?)",
                (name, admin_id)
            ) as cursor:
                await db.commit()
                team_id = cursor.lastrowid
            
            # Добавляем админа в участники
            await self.add_team_member(team_id, admin_id)
            
            return Team(
                id=team_id,
                name=name,
                admin_id=admin_id,
                created_at=datetime.now()
            )
    
    async def get_team(self, team_id: int) -> Optional[Team]:
        """Получить команду"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM teams WHERE id = ?", (team_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    return Team(
                        id=row["id"],
                        name=row["name"],
                        admin_id=row["admin_id"],
                        created_at=datetime.fromisoformat(row["created_at"])
                    )
        return None
    
    async def get_user_teams(self, user_id: int) -> List[Team]:
        """Получить команды пользователя"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """SELECT t.* FROM teams t
                   INNER JOIN team_members tm ON t.id = tm.team_id
                   WHERE tm.user_id = ?""",
                (user_id,)
            ) as cursor:
                rows = await cursor.fetchall()
                return [
                    Team(
                        id=row["id"],
                        name=row["name"],
                        admin_id=row["admin_id"],
                        created_at=datetime.fromisoformat(row["created_at"])
                    )
                    for row in rows
                ]
    
    async def add_team_member(self, team_id: int, user_id: int):
        """Добавить участника в команду"""
        async with aiosqlite.connect(self.db_path) as db:
            try:
                await db.execute(
                    "INSERT INTO team_members (team_id, user_id) VALUES (?, ?)",
                    (team_id, user_id)
                )
                await db.commit()
            except aiosqlite.IntegrityError:
                pass  # Уже участник
    
    async def is_team_member(self, team_id: int, user_id: int) -> bool:
        """Проверить, является ли пользователь участником команды"""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT 1 FROM team_members WHERE team_id = ? AND user_id = ?",
                (team_id, user_id)
            ) as cursor:
                row = await cursor.fetchone()
                return row is not None
    
    async def is_user_admin_of_any_team(self, user_id: int) -> bool:
        """Проверить, является ли пользователь администратором хотя бы одной команды"""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT 1 FROM teams WHERE admin_id = ? LIMIT 1",
                (user_id,)
            ) as cursor:
                row = await cursor.fetchone()
                return row is not None
    
    async def get_team_members(self, team_id: int) -> List[User]:
        """Получить список участников команды"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """SELECT u.* FROM users u
                   INNER JOIN team_members tm ON u.id = tm.user_id
                   WHERE tm.team_id = ?
                   ORDER BY tm.joined_at ASC""",
                (team_id,)
            ) as cursor:
                rows = await cursor.fetchall()
                return [
                    User(
                        id=row["id"],
                        telegram_id=row["telegram_id"],
                        username=row["username"],
                        full_name=row["full_name"],
                        created_at=datetime.fromisoformat(row["created_at"])
                    )
                    for row in rows
                ]
    
    # Методы для работы с ретроспективами
    async def create_retrospective(self, team_id: int, name: str, timer_duration_minutes: Optional[int] = None) -> Retrospective:
        """Создать ретроспективу"""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "INSERT INTO retrospectives (team_id, name, status, timer_duration_minutes) VALUES (?, ?, 'active', ?)",
                (team_id, name, timer_duration_minutes)
            ) as cursor:
                await db.commit()
                retro_id = cursor.lastrowid
            
            return Retrospective(
                id=retro_id,
                team_id=team_id,
                name=name,
                status="active",
                created_at=datetime.now(),
                timer_duration_minutes=timer_duration_minutes,
                timer_started_at=None,
                timer_end_at=None
            )
    
    async def get_retrospective(self, retro_id: int) -> Optional[Retrospective]:
        """Получить ретроспективу"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM retrospectives WHERE id = ?", (retro_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    closed_at = None
                    if row["closed_at"]:
                        closed_at = datetime.fromisoformat(row["closed_at"])
                    
                    timer_end_at = None
                    try:
                        if row["timer_end_at"]:
                            timer_end_at = datetime.fromisoformat(row["timer_end_at"])
                    except (KeyError, IndexError, ValueError):
                        pass
                    
                    timer_duration_minutes = None
                    try:
                        if row["timer_duration_minutes"]:
                            timer_duration_minutes = row["timer_duration_minutes"]
                    except (KeyError, IndexError, ValueError):
                        pass
                    
                    timer_started_at = None
                    try:
                        if row["timer_started_at"]:
                            timer_started_at = datetime.fromisoformat(row["timer_started_at"])
                    except (KeyError, IndexError, ValueError):
                        pass
                    
                    # Вычисляем timer_end_at если таймер запущен
                    if timer_started_at and timer_duration_minutes:
                        timer_end_at = timer_started_at + timedelta(minutes=timer_duration_minutes)
                    
                    return Retrospective(
                        id=row["id"],
                        team_id=row["team_id"],
                        name=row["name"],
                        status=row["status"],
                        created_at=datetime.fromisoformat(row["created_at"]),
                        closed_at=closed_at,
                        timer_end_at=timer_end_at,
                        timer_duration_minutes=timer_duration_minutes,
                        timer_started_at=timer_started_at
                    )
        return None
    
    async def get_team_retrospectives(self, team_id: int, status: str = None) -> List[Retrospective]:
        """Получить ретроспективы команды"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if status:
                async with db.execute(
                    "SELECT * FROM retrospectives WHERE team_id = ? AND status = ? ORDER BY created_at DESC",
                    (team_id, status)
                ) as cursor:
                    rows = await cursor.fetchall()
            else:
                async with db.execute(
                    "SELECT * FROM retrospectives WHERE team_id = ? ORDER BY created_at DESC",
                    (team_id,)
                ) as cursor:
                    rows = await cursor.fetchall()
            
            result = []
            for row in rows:
                closed_at = None
                if row["closed_at"]:
                    closed_at = datetime.fromisoformat(row["closed_at"])
                
                timer_end_at = None
                try:
                    if row["timer_end_at"]:
                        timer_end_at = datetime.fromisoformat(row["timer_end_at"])
                except (KeyError, IndexError, ValueError):
                    pass
                
                timer_duration_minutes = None
                try:
                    if row["timer_duration_minutes"]:
                        timer_duration_minutes = row["timer_duration_minutes"]
                except (KeyError, IndexError, ValueError):
                    pass
                
                timer_started_at = None
                try:
                    if row["timer_started_at"]:
                        timer_started_at = datetime.fromisoformat(row["timer_started_at"])
                except (KeyError, IndexError, ValueError):
                    pass
                
                # Вычисляем timer_end_at если таймер запущен
                if timer_started_at and timer_duration_minutes:
                    timer_end_at = timer_started_at + timedelta(minutes=timer_duration_minutes)
                
                result.append(Retrospective(
                    id=row["id"],
                    team_id=row["team_id"],
                    name=row["name"],
                    status=row["status"],
                    created_at=datetime.fromisoformat(row["created_at"]),
                    closed_at=closed_at,
                    timer_end_at=timer_end_at,
                    timer_duration_minutes=timer_duration_minutes,
                    timer_started_at=timer_started_at
                ))
            return result
    
    async def start_retrospective_timer(self, retro_id: int) -> bool:
        """Запустить таймер ретроспективы"""
        async with aiosqlite.connect(self.db_path) as db:
            retro = await self.get_retrospective(retro_id)
            if not retro or not retro.timer_duration_minutes:
                return False
            
            # Если таймер уже запущен, не запускаем повторно
            if retro.timer_started_at:
                return False
            
            timer_started_at = datetime.now()
            await db.execute(
                "UPDATE retrospectives SET timer_started_at = ? WHERE id = ?",
                (timer_started_at.isoformat(), retro_id)
            )
            await db.commit()
            return True
    
    async def close_retrospective(self, retro_id: int):
        """Закрыть ретроспективу"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE retrospectives SET status = 'closed', closed_at = CURRENT_TIMESTAMP WHERE id = ?",
                (retro_id,)
            )
            await db.commit()
    
    # Методы для работы с карточками
    async def create_card(self, retro_id: int, user_id: int, category: str, text: str, is_anonymous: bool = False) -> Card:
        """Создать карточку"""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "INSERT INTO cards (retro_id, user_id, category, text, is_anonymous) VALUES (?, ?, ?, ?, ?)",
                (retro_id, user_id, category, text, 1 if is_anonymous else 0)
            ) as cursor:
                await db.commit()
                card_id = cursor.lastrowid
            
            return Card(
                id=card_id,
                retro_id=retro_id,
                user_id=user_id,
                category=category,
                text=text,
                votes=0,
                is_anonymous=is_anonymous,
                created_at=datetime.now()
            )
    
    async def get_retrospective_cards(self, retro_id: int, category: str = None) -> List[Card]:
        """Получить карточки ретроспективы"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if category:
                async with db.execute(
                    """SELECT c.*, COUNT(v.user_id) as votes_count
                       FROM cards c
                       LEFT JOIN votes v ON c.id = v.card_id
                       WHERE c.retro_id = ? AND c.category = ?
                       GROUP BY c.id
                       ORDER BY votes_count DESC, c.created_at ASC""",
                    (retro_id, category)
                ) as cursor:
                    rows = await cursor.fetchall()
            else:
                async with db.execute(
                    """SELECT c.*, COUNT(v.user_id) as votes_count
                       FROM cards c
                       LEFT JOIN votes v ON c.id = v.card_id
                       WHERE c.retro_id = ?
                       GROUP BY c.id
                       ORDER BY c.category, votes_count DESC, c.created_at ASC""",
                    (retro_id,)
                ) as cursor:
                    rows = await cursor.fetchall()
            
            cards = []
            for row in rows:
                # Проверяем наличие поля is_anonymous (для совместимости со старыми БД)
                try:
                    is_anonymous = bool(row["is_anonymous"])
                except (KeyError, IndexError):
                    is_anonymous = False
                
                cards.append(Card(
                    id=row["id"],
                    retro_id=row["retro_id"],
                    user_id=row["user_id"],
                    category=row["category"],
                    text=row["text"],
                    votes=row["votes_count"] or 0,
                    is_anonymous=is_anonymous,
                    created_at=datetime.fromisoformat(row["created_at"])
                ))
            return cards
    
    async def vote_card(self, card_id: int, user_id: int) -> bool:
        """Проголосовать за карточку (возвращает True если голос добавлен, False если удален)"""
        async with aiosqlite.connect(self.db_path) as db:
            # Проверяем, есть ли уже голос
            async with db.execute(
                "SELECT 1 FROM votes WHERE card_id = ? AND user_id = ?",
                (card_id, user_id)
            ) as cursor:
                exists = await cursor.fetchone()
            
            if exists:
                # Удаляем голос
                await db.execute(
                    "DELETE FROM votes WHERE card_id = ? AND user_id = ?",
                    (card_id, user_id)
                )
                await db.commit()
                return False
            else:
                # Добавляем голос
                await db.execute(
                    "INSERT INTO votes (card_id, user_id) VALUES (?, ?)",
                    (card_id, user_id)
                )
                await db.commit()
                return True
    
    async def has_user_voted(self, card_id: int, user_id: int) -> bool:
        """Проверить, голосовал ли пользователь за карточку"""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT 1 FROM votes WHERE card_id = ? AND user_id = ?",
                (card_id, user_id)
            ) as cursor:
                return await cursor.fetchone() is not None
    
    async def get_card_info(self, card_id: int) -> Optional[dict]:
        """Получить информацию о карточке (retro_id, category)"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT retro_id, category FROM cards WHERE id = ?", (card_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    return {"retro_id": row["retro_id"], "category": row["category"]}
        return None
    
    # Методы для работы с пригласительными ссылками
    async def create_team_invite(self, team_id: int, created_by: int, expires_days: int = 30) -> TeamInvite:
        """Создать пригласительную ссылку для команды"""
        invite_code = secrets.token_urlsafe(16)
        expires_at = datetime.now() + timedelta(days=expires_days)
        
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                """INSERT INTO team_invites (team_id, invite_code, created_by, expires_at)
                   VALUES (?, ?, ?, ?)""",
                (team_id, invite_code, created_by, expires_at)
            ) as cursor:
                await db.commit()
                invite_id = cursor.lastrowid
        
        return TeamInvite(
            id=invite_id,
            team_id=team_id,
            invite_code=invite_code,
            created_by=created_by,
            created_at=datetime.now(),
            expires_at=expires_at,
            is_active=True
        )
    
    async def get_team_invite(self, invite_code: str) -> Optional[TeamInvite]:
        """Получить пригласительную ссылку по коду"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """SELECT * FROM team_invites 
                   WHERE invite_code = ? AND is_active = 1 
                   AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)""",
                (invite_code,)
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    expires_at = None
                    if row["expires_at"]:
                        expires_at = datetime.fromisoformat(row["expires_at"])
                    return TeamInvite(
                        id=row["id"],
                        team_id=row["team_id"],
                        invite_code=row["invite_code"],
                        created_by=row["created_by"],
                        created_at=datetime.fromisoformat(row["created_at"]),
                        expires_at=expires_at,
                        is_active=bool(row["is_active"])
                    )
        return None
    
    async def get_team_invites(self, team_id: int) -> List[TeamInvite]:
        """Получить все активные пригласительные ссылки команды"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """SELECT * FROM team_invites 
                   WHERE team_id = ? AND is_active = 1
                   ORDER BY created_at DESC""",
                (team_id,)
            ) as cursor:
                rows = await cursor.fetchall()
                result = []
                for row in rows:
                    expires_at = None
                    if row["expires_at"]:
                        expires_at = datetime.fromisoformat(row["expires_at"])
                    result.append(TeamInvite(
                        id=row["id"],
                        team_id=row["team_id"],
                        invite_code=row["invite_code"],
                        created_by=row["created_by"],
                        created_at=datetime.fromisoformat(row["created_at"]),
                        expires_at=expires_at,
                        is_active=bool(row["is_active"])
                    ))
                return result
    
    async def deactivate_invite(self, invite_code: str):
        """Деактивировать пригласительную ссылку"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE team_invites SET is_active = 0 WHERE invite_code = ?",
                (invite_code,)
            )
            await db.commit()
    
    # Методы для работы с участниками ретроспектив
    async def add_retro_member(self, retro_id: int, user_id: int):
        """Добавить участника в ретроспективу"""
        async with aiosqlite.connect(self.db_path) as db:
            try:
                await db.execute(
                    "INSERT INTO retro_members (retro_id, user_id) VALUES (?, ?)",
                    (retro_id, user_id)
                )
                await db.commit()
            except aiosqlite.IntegrityError:
                pass  # Уже участник
    
    async def is_retro_member(self, retro_id: int, user_id: int) -> bool:
        """Проверить, является ли пользователь участником ретроспективы"""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT 1 FROM retro_members WHERE retro_id = ? AND user_id = ?",
                (retro_id, user_id)
            ) as cursor:
                return await cursor.fetchone() is not None
    
    async def get_retro_members(self, retro_id: int) -> List[RetroMember]:
        """Получить список участников ретроспективы"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM retro_members WHERE retro_id = ?",
                (retro_id,)
            ) as cursor:
                rows = await cursor.fetchall()
                return [
                    RetroMember(
                        retro_id=row["retro_id"],
                        user_id=row["user_id"],
                        joined_at=datetime.fromisoformat(row["joined_at"])
                    )
                    for row in rows
                ]
    
    async def delete_team(self, team_id: int):
        """Удалить команду и все связанные данные"""
        async with aiosqlite.connect(self.db_path) as db:
            # Удаляем голоса (через карточки)
            await db.execute("""
                DELETE FROM votes 
                WHERE card_id IN (
                    SELECT id FROM cards 
                    WHERE retro_id IN (
                        SELECT id FROM retrospectives WHERE team_id = ?
                    )
                )
            """, (team_id,))
            
            # Удаляем карточки
            await db.execute("""
                DELETE FROM cards 
                WHERE retro_id IN (
                    SELECT id FROM retrospectives WHERE team_id = ?
                )
            """, (team_id,))
            
            # Удаляем участников ретроспектив
            await db.execute("""
                DELETE FROM retro_members 
                WHERE retro_id IN (
                    SELECT id FROM retrospectives WHERE team_id = ?
                )
            """, (team_id,))
            
            # Удаляем ретроспективы
            await db.execute("DELETE FROM retrospectives WHERE team_id = ?", (team_id,))
            
            # Удаляем пригласительные ссылки
            await db.execute("DELETE FROM team_invites WHERE team_id = ?", (team_id,))
            
            # Удаляем участников команды
            await db.execute("DELETE FROM team_members WHERE team_id = ?", (team_id,))
            
            # Удаляем команду
            await db.execute("DELETE FROM teams WHERE id = ?", (team_id,))
            
            await db.commit()
    
    async def get_user_retrospectives(self, user_id: int, team_id: int = None) -> List[Retrospective]:
        """Получить ретроспективы, в которых участвует пользователь"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if team_id:
                async with db.execute(
                    """SELECT r.* FROM retrospectives r
                       INNER JOIN retro_members rm ON r.id = rm.retro_id
                       WHERE rm.user_id = ? AND r.team_id = ?
                       ORDER BY r.created_at DESC""",
                    (user_id, team_id)
                ) as cursor:
                    rows = await cursor.fetchall()
            else:
                async with db.execute(
                    """SELECT r.* FROM retrospectives r
                       INNER JOIN retro_members rm ON r.id = rm.retro_id
                       WHERE rm.user_id = ?
                       ORDER BY r.created_at DESC""",
                    (user_id,)
                ) as cursor:
                    rows = await cursor.fetchall()
            
            result = []
            for row in rows:
                closed_at = None
                if row["closed_at"]:
                    closed_at = datetime.fromisoformat(row["closed_at"])
                result.append(Retrospective(
                    id=row["id"],
                    team_id=row["team_id"],
                    name=row["name"],
                    status=row["status"],
                    created_at=datetime.fromisoformat(row["created_at"]),
                    closed_at=closed_at
                ))
            return result
    
    # Методы для работы с пригласительными ссылками ретроспектив
    async def create_retro_invite(self, retro_id: int, created_by: int, expires_days: int = 30) -> RetroInvite:
        """Создать пригласительную ссылку для ретроспективы"""
        invite_code = secrets.token_urlsafe(16)
        expires_at = datetime.now() + timedelta(days=expires_days)
        
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                """INSERT INTO retro_invites (retro_id, invite_code, created_by, expires_at)
                   VALUES (?, ?, ?, ?)""",
                (retro_id, invite_code, created_by, expires_at)
            ) as cursor:
                await db.commit()
                invite_id = cursor.lastrowid
        
        return RetroInvite(
            id=invite_id,
            retro_id=retro_id,
            invite_code=invite_code,
            created_by=created_by,
            created_at=datetime.now(),
            expires_at=expires_at,
            is_active=True
        )
    
    async def get_retro_invite(self, invite_code: str) -> Optional[RetroInvite]:
        """Получить пригласительную ссылку ретроспективы по коду"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """SELECT * FROM retro_invites 
                   WHERE invite_code = ? AND is_active = 1 
                   AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)""",
                (invite_code,)
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    expires_at = None
                    if row["expires_at"]:
                        expires_at = datetime.fromisoformat(row["expires_at"])
                    return RetroInvite(
                        id=row["id"],
                        retro_id=row["retro_id"],
                        invite_code=row["invite_code"],
                        created_by=row["created_by"],
                        created_at=datetime.fromisoformat(row["created_at"]),
                        expires_at=expires_at,
                        is_active=bool(row["is_active"])
                    )
        return None
    
    async def get_retro_invites(self, retro_id: int) -> List[RetroInvite]:
        """Получить все активные пригласительные ссылки ретроспективы"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """SELECT * FROM retro_invites 
                   WHERE retro_id = ? AND is_active = 1
                   ORDER BY created_at DESC""",
                (retro_id,)
            ) as cursor:
                rows = await cursor.fetchall()
                result = []
                for row in rows:
                    expires_at = None
                    if row["expires_at"]:
                        expires_at = datetime.fromisoformat(row["expires_at"])
                    result.append(RetroInvite(
                        id=row["id"],
                        retro_id=row["retro_id"],
                        invite_code=row["invite_code"],
                        created_by=row["created_by"],
                        created_at=datetime.fromisoformat(row["created_at"]),
                        expires_at=expires_at,
                        is_active=bool(row["is_active"])
                    ))
                return result


# Глобальный экземпляр БД
db = Database()


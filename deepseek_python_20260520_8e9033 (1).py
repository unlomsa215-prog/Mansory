# main.py
import logging
import random
import asyncio
import json
import os
from datetime import datetime
from typing import Dict, Optional, Any, List

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, 
    filters, ContextTypes, CallbackQueryHandler
)

# ========== КОНФИГУРАЦИЯ ==========
# НАСТРОЙТЕ ЭТИ ПАРАМЕТРЫ!
BOT_TOKEN = "8985357607:AAFZv1AVUlz7S-ZUm4K3G8C7KJtIg2QXuO4"  # ВСТАВЬТЕ СВОЙ ТОКЕН!
ADMIN_IDS = [123456789]  # ВСТАВЬТЕ СВОЙ ID!
SUPPORT_USERNAME = "@Lollywhatme"  # Ваш юзернейм поддержки
CHAT_USERNAME = "@meloverfinnnchat"  # Ваш чат
CHANNEL_USERNAME = "@mansorybot_newstgk"  # Ваш канал
BOT_NAME = "MEGASTAR"
BOT_VERSION = "2.0"

# ========== БАЗА ДАННЫХ ==========
class Database:
    def __init__(self, db_file='database.json'):
        self.db_file = db_file
        self.data = self.load_data()
    
    def load_data(self):
        if os.path.exists(self.db_file):
            try:
                with open(self.db_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return {"users": {}, "banned": []}
        return {"users": {}, "banned": []}
    
    def save_data(self):
        with open(self.db_file, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)
    
    def get_user(self, user_id: int) -> Dict:
        uid = str(user_id)
        if uid not in self.data["users"]:
            self.data["users"][uid] = {
                "balance": 5000,
                "games_played": 0,
                "games_won": 0,
                "total_bet": 0,
                "total_win": 0,
                "last_bonus": 0,
                "first_name": "",
                "username": ""
            }
            self.save_data()
        return self.data["users"][uid]
    
    def get_balance(self, user_id: int) -> int:
        return self.get_user(user_id).get("balance", 0)
    
    def update_balance(self, user_id: int, amount: int):
        user = self.get_user(user_id)
        user["balance"] = user.get("balance", 0) + amount
        self.save_data()
    
    def update_stats(self, user_id: int, bet: int, win: int = 0, is_win: bool = False):
        user = self.get_user(user_id)
        user["games_played"] = user.get("games_played", 0) + 1
        user["total_bet"] = user.get("total_bet", 0) + bet
        if is_win:
            user["games_won"] = user.get("games_won", 0) + 1
            user["total_win"] = user.get("total_win", 0) + win
        self.save_data()
    
    def is_banned(self, user_id: int) -> bool:
        return str(user_id) in self.data["banned"]
    
    def ban_user(self, user_id: int) -> bool:
        uid = str(user_id)
        if uid in self.data["banned"]:
            return False
        self.data["banned"].append(uid)
        self.save_data()
        return True
    
    def unban_user(self, user_id: int) -> bool:
        uid = str(user_id)
        if uid not in self.data["banned"]:
            return False
        self.data["banned"].remove(uid)
        self.save_data()
        return True
    
    def get_top_users(self, limit: int = 15) -> List:
        users = []
        for uid, data in self.data["users"].items():
            users.append((uid, data))
        users.sort(key=lambda x: x[1].get("balance", 0), reverse=True)
        return users[:limit]
    
    def get_registered_count(self) -> int:
        return len(self.data["users"])
    
    def get_all_users(self) -> Dict:
        return self.data["users"]
    
    def get_user_info(self, user_id: str) -> Optional[Dict]:
        return self.data["users"].get(user_id)

# ========== НАСТРОЙКИ ==========
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

db = Database()

# Время кд бонуса (1 час)
BONUS_COOLDOWN = 3600

# Активные игры
active_dice_games: Dict[str, Dict] = {}
active_tower_games: Dict[str, Dict] = {}

# ========== ЭМОДЗИ ==========
EMOJI = {
    "dart": "🎯",
    "coin": "💎",
    "bonus": "🎁",
    "win": "✅",
    "lose": "❌",
    "party": "🎉",
    "admin": "👑",
    "ban": "🔨",
    "unban": "🔓",
    "dice": "🎲",
    "join": "🤝",
    "cancel": "❌",
    "tower": "🗼",
    "crash": "💥",
    "gem": "💎",
    "sword": "⚔️",
    "crown": "👑",
    "coinflip": "🪙",
    "race": "🏎️",
    "card": "🃏",
    "stats": "📊",
    "top": "🏆",
    "support": "🆘",
    "info": "ℹ️",
    "warning": "⚠️",
    "fire": "🔥",
    "star": "⭐",
    "shield": "🛡️",
    "target": "🎯",
    "magic": "✨"
}

# ========== ИГРЫ 50/50 ==========
GAMES_50 = {
    'монетка': {'emoji': '🪙', 'name': 'МОНЕТКА', 'desc': 'Орёл или Решка?', 'mult': 2.0, 
                'options': {'орёл': 'heads', 'решка': 'tails'}},
    'дуэль': {'emoji': '⚔️', 'name': 'ДУЭЛЬ', 'desc': 'Ты или противник?', 'mult': 2.0,
              'options': {'я': 'me', 'противник': 'enemy'}},
    'гонки': {'emoji': '🏎️', 'name': 'ГОНКИ', 'desc': 'Красный или Синий?', 'mult': 2.0,
              'options': {'красный': 'red', 'синий': 'blue'}},
    'карта': {'emoji': '🃏', 'name': 'КАРТА', 'desc': 'Чёрная или Красная?', 'mult': 2.0,
              'options': {'чёрная': 'black', 'красная': 'red'}},
    'кристалл': {'emoji': '💎', 'name': 'КРИСТАЛЛ', 'desc': 'Свет или Тьма?', 'mult': 2.0,
                 'options': {'свет': 'light', 'тьма': 'dark'}}
}

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========
def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

def format_number(num: int) -> str:
    """Форматирование числа с разделителями"""
    return f"{num:,}".replace(",", " ")

def get_multiplier_emoji(mult: float) -> str:
    if mult >= 10:
        return "🔥"
    elif mult >= 5:
        return "⭐"
    elif mult >= 2:
        return "✨"
    return "💰"

# ========== КЛАВИАТУРЫ ==========
def get_main_keyboard(user_id: int = None) -> InlineKeyboardMarkup:
    """Главное меню"""
    keyboard = [
        [InlineKeyboardButton(f"{EMOJI['coin']} Баланс", callback_data='balance'),
         InlineKeyboardButton(f"{EMOJI['bonus']} Бонус", callback_data='bonus')],
        [InlineKeyboardButton(f"{EMOJI['dart']} Дартс", callback_data='darts_info'),
         InlineKeyboardButton(f"{EMOJI['dice']} Кости", callback_data='dice_info'),
         InlineKeyboardButton(f"{EMOJI['tower']} Башня", callback_data='tower_info')],
        [InlineKeyboardButton(f"{EMOJI['coinflip']} Игры 50/50", callback_data='games50_info'),
         InlineKeyboardButton(f"{EMOJI['top']} Топ 15", callback_data='top15')],
        [InlineKeyboardButton(f"{EMOJI['stats']} Профиль", callback_data='profile'),
         InlineKeyboardButton(f"{EMOJI['info']} Помощь", callback_data='help_info')],
        [InlineKeyboardButton(f"{EMOJI['support']} Поддержка", url=f'https://t.me/{SUPPORT_USERNAME}'),
         InlineKeyboardButton(f"{EMOJI['fire']} Канал", url=f'https://t.me/{CHANNEL_USERNAME}')],
    ]
    
    if user_id and is_admin(user_id):
        keyboard.append([InlineKeyboardButton(f"{EMOJI['admin']} Админ панель", callback_data='admin_panel')])
    
    return InlineKeyboardMarkup(keyboard)

def get_admin_panel_keyboard() -> InlineKeyboardMarkup:
    """Админ панель"""
    keyboard = [
        [InlineKeyboardButton(f"{EMOJI['coin']} Выдать MS", callback_data='admin_give')],
        [InlineKeyboardButton(f"{EMOJI['coin']} Забрать MS", callback_data='admin_take')],
        [InlineKeyboardButton(f"{EMOJI['ban']} Забанить", callback_data='admin_ban')],
        [InlineKeyboardButton(f"{EMOJI['unban']} Разбанить", callback_data='admin_unban')],
        [InlineKeyboardButton(f"{EMOJI['stats']} Статистика", callback_data='admin_stats')],
        [InlineKeyboardButton(f"{EMOJI['shield']} Список банов", callback_data='admin_bans')],
        [InlineKeyboardButton(f"{EMOJI['cancel']} Назад", callback_data='back_to_main')]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_tower_keyboard(game_id: str, level: int) -> InlineKeyboardMarkup:
    """Клавиатура для башни"""
    keyboard = []
    row = []
    for i in range(1, 9):
        if i < level:
            continue
        btn_text = f"{EMOJI['tower']} {i}" if i == level else f"❓ {i}"
        row.append(InlineKeyboardButton(btn_text, callback_data=f'tower_step_{game_id}_{i}'))
        if len(row) == 4:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    
    keyboard.append([InlineKeyboardButton(f"{EMOJI['coin']} Забрать выигрыш", callback_data=f'tower_cashout_{game_id}')])
    keyboard.append([InlineKeyboardButton(f"{EMOJI['cancel']} Назад", callback_data='back_to_main')])
    return InlineKeyboardMarkup(keyboard)

def get_back_keyboard() -> InlineKeyboardMarkup:
    """Кнопка назад"""
    return InlineKeyboardMarkup([[InlineKeyboardButton(f"{EMOJI['cancel']} Назад", callback_data='back_to_main')]])

# ========== ОСНОВНЫЕ КОМАНДЫ ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик /start"""
    user = update.effective_user
    
    if db.is_banned(user.id):
        await update.message.reply_text(
            f"{EMOJI['ban']} <b>ВЫ ЗАБЛОКИРОВАНЫ!</b>\n\n"
            f"Вы не можете использовать этого бота.\n"
            f"По вопросам: @{SUPPORT_USERNAME}",
            parse_mode='HTML'
        )
        return
    
    # Регистрация пользователя
    user_data = db.get_user(user.id)
    user_data['username'] = user.username or ''
    user_data['first_name'] = user.first_name
    db.save_data()
    
    balance = db.get_balance(user.id)
    
    welcome_text = (
        f"{EMOJI['star']} <b>ДОБРО ПОЖАЛОВАТЬ В {BOT_NAME}!</b> {EMOJI['star']}\n\n"
        f"👤 <b>Игрок:</b> {user.first_name}\n"
        f"{EMOJI['coin']} <b>Баланс:</b> {format_number(balance)} MS\n\n"
        f"{EMOJI['fire']} <b>ДОСТУПНЫЕ ИГРЫ:</b>\n"
        f"┌ {EMOJI['dart']} <b>Дартс</b> — x2.05 / x3.1\n"
        f"├ {EMOJI['dice']} <b>Кости</b> — мультиплеер (2-8 игроков)\n"
        f"├ {EMOJI['dice']} <b>Кубик</b> — >3 / <3 (x2.1)\n"
        f"├ {EMOJI['tower']} <b>Башня</b> — множители до x100\n"
        f"└ {EMOJI['coinflip']} <b>5 игр 50/50</b> — x2.0\n\n"
        f"{EMOJI['bonus']} <b>Бонус:</b> +2500 MS | Раз в час\n"
        f"{EMOJI['magic']} <b>Переводы:</b> ответь на сообщение \"дать [сумма]\"\n\n"
        f"<i>Используй кнопки ниже для навигации!</i>"
    )
    
    await update.message.reply_text(
        welcome_text,
        parse_mode='HTML',
        reply_markup=get_main_keyboard(user.id)
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда помощи"""
    user = update.effective_user
    
    if db.is_banned(user.id):
        await update.message.reply_text(f"{EMOJI['ban']} Вы заблокированы!", parse_mode='HTML')
        return
    
    help_text = (
        f"{EMOJI['info']} <b>ПОМОЩЬ ПО БОТУ {BOT_NAME}</b> {EMOJI['info']}\n"
        f"└ <b>Версия:</b> {BOT_VERSION}\n\n"
        f"{EMOJI['fire']} <b>КОМАНДЫ:</b>\n"
        f"┌ /start — Главное меню\n"
        f"├ /balance — Проверить баланс\n"
        f"├ /bonus — Получить бонус\n"
        f"├ /top — Топ 15 богатых\n"
        f"└ /help — Эта справка\n\n"
        f"{EMOJI['dart']} <b>ИГРЫ:</b>\n"
        f"┌ <code>дартс [сумма] [красное/белое/центр]</code>\n"
        f"├ <code>кубик [сумма] [больше/меньше]</code>\n"
        f"├ <code>кости [сумма] [игроки 2-8]</code>\n"
        f"├ <code>башня [сумма]</code>\n"
        f"└ <code>[монетка/дуэль/гонки/карта/кристалл] [сумма] [выбор]</code>\n\n"
        f"{EMOJI['support']} <b>Поддержка:</b> @{SUPPORT_USERNAME}"
    )
    
    await update.message.reply_text(
        help_text,
        parse_mode='HTML',
        reply_markup=get_main_keyboard(user.id)
    )

async def balance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать баланс"""
    user = update.effective_user
    
    if db.is_banned(user.id):
        await update.message.reply_text(f"{EMOJI['ban']} Вы заблокированы!", parse_mode='HTML')
        return
    
    balance = db.get_balance(user.id)
    user_data = db.get_user(user.id)
    games_played = user_data.get('games_played', 0)
    games_won = user_data.get('games_won', 0)
    win_rate = (games_won / games_played * 100) if games_played > 0 else 0
    
    text = (
        f"{EMOJI['stats']} <b>ПРОФИЛЬ ИГРОКА</b> {EMOJI['stats']}\n\n"
        f"👤 <b>Имя:</b> {user.first_name}\n"
        f"🆔 <b>ID:</b> <code>{user.id}</code>\n\n"
        f"{EMOJI['coin']} <b>Баланс:</b> {format_number(balance)} MS\n\n"
        f"{EMOJI['fire']} <b>СТАТИСТИКА:</b>\n"
        f"┌ 📊 Игр сыграно: {games_played}\n"
        f"├ 🏆 Побед: {games_won}\n"
        f"└ 📈 Винрейт: {win_rate:.1f}%\n\n"
        f"<i>Используй бонус каждые 60 минут!</i>"
    )
    
    await update.message.reply_text(
        text,
        parse_mode='HTML',
        reply_markup=get_main_keyboard(user.id)
    )

async def top15_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Топ 15 богатых"""
    users = db.get_top_users(15)
    
    if not users:
        await update.message.reply_text(f"{EMOJI['stats']} Нет игроков в топе!", parse_mode='HTML')
        return
    
    text = f"{EMOJI['top']} <b>ТОП 15 БОГАТЫХ ИГРОКОВ</b> {EMOJI['top']}\n\n"
    
    medals = ["🥇", "🥈", "🥉", "📌", "📌", "📌", "📌", "📌", "📌", "📌", "📌", "📌", "📌", "📌", "📌"]
    
    for i, (uid, data) in enumerate(users):
        name = data.get('first_name', f'Игрок{uid[:6]}')
        balance = data.get('balance', 0)
        medal = medals[i] if i < len(medals) else "📍"
        text += f"{medal} <b>{i+1}.</b> {name[:20]} — {EMOJI['coin']} {format_number(balance)} MS\n"
    
    await update.message.reply_text(
        text,
        parse_mode='HTML',
        reply_markup=get_main_keyboard(update.effective_user.id)
    )

async def bonus_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получить бонус"""
    user = update.effective_user
    
    if db.is_banned(user.id):
        await update.message.reply_text(f"{EMOJI['ban']} Вы заблокированы!", parse_mode='HTML')
        return
    
    user_data = db.get_user(user.id)
    last_bonus = user_data.get('last_bonus', 0)
    current_time = datetime.now().timestamp()
    
    if current_time - last_bonus < BONUS_COOLDOWN:
        remaining = BONUS_COOLDOWN - (current_time - last_bonus)
        minutes = int(remaining // 60)
        seconds = int(remaining % 60)
        text = (
            f"{EMOJI['warning']} <b>Бонус уже получен!</b>\n\n"
            f"⏰ Следующий через: {minutes} мин {seconds} сек\n\n"
            f"{EMOJI['coin']} Бонус: +2500 MS"
        )
        await update.message.reply_text(text, parse_mode='HTML')
        return
    
    db.update_balance(user.id, 2500)
    user_data['last_bonus'] = current_time
    db.save_data()
    balance = db.get_balance(user.id)
    
    text = (
        f"{EMOJI['bonus']} <b>БОНУС ПОЛУЧЕН!</b> {EMOJI['bonus']}\n\n"
        f"{EMOJI['coin']} +2500 MS\n"
        f"💰 <b>Баланс:</b> {format_number(balance)} MS\n\n"
        f"⏰ Следующий бонус через 1 час"
    )
    
    await update.message.reply_text(
        text,
        parse_mode='HTML',
        reply_markup=get_main_keyboard(user.id)
    )

# ========== ПЕРЕВОДЫ ==========
async def transfer_coins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Перевод монет"""
    if not update.message.reply_to_message:
        await update.message.reply_text(
            f"{EMOJI['lose']} <b>Ответьте на сообщение игрока!</b>\n\n"
            "Формат: <code>дать 1000</code>",
            parse_mode='HTML'
        )
        return
    
    sender = update.effective_user
    receiver = update.message.reply_to_message.from_user
    
    if sender.id == receiver.id:
        await update.message.reply_text(f"{EMOJI['lose']} Нельзя перевести самому себе!", parse_mode='HTML')
        return
    
    parts = update.message.text.split()
    if len(parts) < 2:
        await update.message.reply_text(
            f"{EMOJI['lose']} <b>Неверный формат!</b>\nИспользуй: <code>дать 1000</code>",
            parse_mode='HTML'
        )
        return
    
    try:
        amount = int(parts[1])
    except ValueError:
        await update.message.reply_text(f"{EMOJI['lose']} Сумма должна быть числом!", parse_mode='HTML')
        return
    
    if amount <= 0:
        await update.message.reply_text(f"{EMOJI['lose']} Сумма должна быть больше 0!", parse_mode='HTML')
        return
    
    sender_balance = db.get_balance(sender.id)
    if amount > sender_balance:
        await update.message.reply_text(
            f"{EMOJI['lose']} <b>Недостаточно средств!</b>\n"
            f"💰 Ваш баланс: {format_number(sender_balance)} MS",
            parse_mode='HTML'
        )
        return
    
    db.update_balance(sender.id, -amount)
    db.update_balance(receiver.id, amount)
    
    await update.message.reply_text(
        f"{EMOJI['magic']} <b>ПЕРЕВОД ВЫПОЛНЕН!</b> {EMOJI['magic']}\n\n"
        f"👤 <b>От:</b> {sender.first_name}\n"
        f"👤 <b>Кому:</b> {receiver.first_name}\n"
        f"{EMOJI['coin']} <b>Сумма:</b> {format_number(amount)} MS\n\n"
        f"💰 <b>Ваш баланс:</b> {format_number(db.get_balance(sender.id))} MS",
        parse_mode='HTML'
    )

# ========== ИГРА ДАРТС ==========
async def darts_game(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Игра в дартс"""
    user = update.effective_user
    
    if db.is_banned(user.id):
        await update.message.reply_text(f"{EMOJI['ban']} Вы заблокированы!", parse_mode='HTML')
        return
    
    parts = update.message.text.split()
    
    if len(parts) < 3:
        await update.message.reply_text(
            f"{EMOJI['dart']} <b>ИГРА ДАРТС</b> {EMOJI['dart']}\n\n"
            f"📝 <b>Формат:</b> <code>дартс [сумма] [красное/белое/центр]</code>\n\n"
            f"🎯 <b>Примеры:</b>\n"
            f"┌ <code>дартс 100 красное</code>\n"
            f"├ <code>дартс 500 белое</code>\n"
            f"└ <code>дартс 1000 центр</code>\n\n"
            f"💰 <b>Множители:</b>\n"
            f"┌ 🔴 Красное: <b>x2.05</b>\n"
            f"├ ⚪ Белое: <b>x2.05</b>\n"
            f"└ 🟡 Центр: <b>x3.1</b>",
            parse_mode='HTML'
        )
        return
    
    try:
        bet_amount = int(parts[1])
        bet_color = parts[2].lower()
    except ValueError:
        await update.message.reply_text(f"{EMOJI['lose']} Сумма должна быть числом!", parse_mode='HTML')
        return
    
    color_map = {'красное': 'red', 'белое': 'white', 'центр': 'center'}
    if bet_color not in color_map:
        await update.message.reply_text(
            f"{EMOJI['lose']} Доступные цвета: красное, белое, центр",
            parse_mode='HTML'
        )
        return
    
    balance = db.get_balance(user.id)
    if bet_amount <= 0:
        await update.message.reply_text(f"{EMOJI['lose']} Ставка должна быть больше 0!", parse_mode='HTML')
        return
    
    if bet_amount > balance:
        await update.message.reply_text(
            f"{EMOJI['lose']} Недостаточно средств!\n💰 Баланс: {format_number(balance)} MS",
            parse_mode='HTML'
        )
        return
    
    # Списываем ставку
    db.update_balance(user.id, -bet_amount)
    db.update_stats(user.id, bet_amount)
    
    # Анимация
    msg = await update.message.reply_text(f"{EMOJI['dart']} <b>БРОСОК...</b>", parse_mode='HTML')
    await asyncio.sleep(0.8)
    
    # Результат с весами
    colors = ['red', 'white', 'center']
    weights = [0.4, 0.4, 0.2]
    result_color = random.choices(colors, weights=weights)[0]
    
    # Анимация полета дротика
    for _ in range(3):
        await msg.edit_text(f"{EMOJI['dart']}➡️ <b>БРОСОК...</b>", parse_mode='HTML')
        await asyncio.sleep(0.2)
        await msg.edit_text(f"➡️{EMOJI['dart']} <b>БРОСОК...</b>", parse_mode='HTML')
        await asyncio.sleep(0.2)
    
    # Результат
    if result_color == 'red':
        result_text = f"{EMOJI['dart']}🔴 <b>ПОПАДАНИЕ В КРАСНОЕ!</b>"
        multiplier = 2.05
    elif result_color == 'white':
        result_text = f"{EMOJI['dart']}⚪ <b>ПОПАДАНИЕ В БЕЛОЕ!</b>"
        multiplier = 2.05
    else:
        result_text = f"{EMOJI['dart']}🟡 <b>ПОПАДАНИЕ В ЦЕНТР!</b>"
        multiplier = 3.1
    
    await msg.edit_text(result_text, parse_mode='HTML')
    await asyncio.sleep(1)
    
    if color_map[bet_color] == result_color:
        win_amount = int(bet_amount * multiplier)
        db.update_balance(user.id, win_amount)
        db.update_stats(user.id, bet_amount, win_amount, True)
        new_balance = db.get_balance(user.id)
        
        await update.message.reply_text(
            f"{EMOJI['win']} <b>ПОБЕДА!</b> {get_multiplier_emoji(multiplier)}\n\n"
            f"🎯 Множитель: <b>x{multiplier}</b>\n"
            f"{EMOJI['coin']} +{format_number(win_amount)} MS\n\n"
            f"💰 <b>Баланс:</b> {format_number(new_balance)} MS",
            parse_mode='HTML',
            reply_markup=get_main_keyboard(user.id)
        )
    else:
        new_balance = db.get_balance(user.id)
        await update.message.reply_text(
            f"{EMOJI['lose']} <b>ПРОИГРЫШ!</b>\n\n"
            f"{EMOJI['coin']} -{format_number(bet_amount)} MS\n\n"
            f"💰 <b>Баланс:</b> {format_number(new_balance)} MS",
            parse_mode='HTML',
            reply_markup=get_main_keyboard(user.id)
        )

# ========== ИГРА КУБИК ==========
async def dice_game(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Игра в кубик (больше/меньше 3)"""
    user = update.effective_user
    
    if db.is_banned(user.id):
        await update.message.reply_text(f"{EMOJI['ban']} Вы заблокированы!", parse_mode='HTML')
        return
    
    parts = update.message.text.split()
    
    if len(parts) < 3:
        await update.message.reply_text(
            f"{EMOJI['dice']} <b>ИГРА КУБИК</b> {EMOJI['dice']}\n\n"
            f"📝 <b>Формат:</b> <code>кубик [сумма] [больше/меньше]</code>\n\n"
            f"🎯 <b>Примеры:</b>\n"
            f"┌ <code>кубик 100 больше</code>\n"
            f"└ <code>кубик 50 меньше</code>\n\n"
            f"📊 <b>Правила:</b>\n"
            f"┌ Выпадает число от 1 до 6\n"
            f"├ >3 — победа при выборе \"больше\"\n"
            f"├ <3 — победа при выборе \"меньше\"\n"
            f"└ 3 — возврат ставки\n\n"
            f"💰 <b>Выигрыш:</b> x2.1",
            parse_mode='HTML'
        )
        return
    
    try:
        bet_amount = int(parts[1])
        choice = parts[2].lower()
    except ValueError:
        await update.message.reply_text(f"{EMOJI['lose']} Сумма должна быть числом!", parse_mode='HTML')
        return
    
    if bet_amount <= 0:
        await update.message.reply_text(f"{EMOJI['lose']} Ставка должна быть больше 0!", parse_mode='HTML')
        return
    
    if choice not in ['больше', 'меньше']:
        await update.message.reply_text(f"{EMOJI['lose']} Выберите: больше или меньше!", parse_mode='HTML')
        return
    
    balance = db.get_balance(user.id)
    if bet_amount > balance:
        await update.message.reply_text(
            f"{EMOJI['lose']} Недостаточно средств!\n💰 Баланс: {format_number(balance)} MS",
            parse_mode='HTML'
        )
        return
    
    # Списываем ставку
    db.update_balance(user.id, -bet_amount)
    db.update_stats(user.id, bet_amount)
    
    # Бросок кубика
    msg = await update.message.reply_dice(emoji="🎲")
    await asyncio.sleep(2)
    
    roll = msg.dice.value
    
    if roll > 3:
        result = "больше"
    elif roll < 3:
        result = "меньше"
    else:
        result = "ровно"
    
    if result == choice:
        win_amount = int(bet_amount * 2.1)
        db.update_balance(user.id, win_amount)
        db.update_stats(user.id, bet_amount, win_amount, True)
        new_balance = db.get_balance(user.id)
        
        await update.message.reply_text(
            f"{EMOJI['win']} <b>ПОБЕДА!</b> {EMOJI['fire']}\n\n"
            f"🎲 <b>Выпало:</b> {roll}\n"
            f"📊 <b>Ваш выбор:</b> {choice.upper()}\n"
            f"{EMOJI['coin']} <b>+{format_number(win_amount)} MS</b> (x2.1)\n\n"
            f"💰 <b>Баланс:</b> {format_number(new_balance)} MS",
            parse_mode='HTML',
            reply_markup=get_main_keyboard(user.id)
        )
    elif result == "ровно":
        db.update_balance(user.id, bet_amount)
        new_balance = db.get_balance(user.id)
        
        await update.message.reply_text(
            f"⚖️ <b>НИЧЬЯ!</b>\n\n"
            f"🎲 <b>Выпало:</b> {roll}\n"
            f"{EMOJI['coin']} <b>Ставка возвращена:</b> {format_number(bet_amount)} MS\n\n"
            f"💰 <b>Баланс:</b> {format_number(new_balance)} MS",
            parse_mode='HTML',
            reply_markup=get_main_keyboard(user.id)
        )
    else:
        new_balance = db.get_balance(user.id)
        
        await update.message.reply_text(
            f"{EMOJI['lose']} <b>ПРОИГРЫШ!</b>\n\n"
            f"🎲 <b>Выпало:</b> {roll}\n"
            f"📊 <b>Ваш выбор:</b> {choice.upper()}\n"
            f"{EMOJI['coin']} <b>-{format_number(bet_amount)} MS</b>\n\n"
            f"💰 <b>Баланс:</b> {format_number(new_balance)} MS",
            parse_mode='HTML',
            reply_markup=get_main_keyboard(user.id)
        )

# ========== ИГРЫ 50/50 ==========
async def game50_handler(update: Update, context: ContextTypes.DEFAULT_TYPE, game_type: str):
    """Обработчик игр 50/50"""
    user = update.effective_user
    
    if db.is_banned(user.id):
        await update.message.reply_text(f"{EMOJI['ban']} Вы заблокированы!", parse_mode='HTML')
        return
    
    game = GAMES_50.get(game_type)
    if not game:
        return
    
    parts = update.message.text.split()
    
    if len(parts) < 3:
        options = list(game['options'].keys())
        options_text = "/".join(options)
        await update.message.reply_text(
            f"{game['emoji']} <b>{game['name']}</b> {game['emoji']}\n\n"
            f"📝 <b>Формат:</b> <code>{game_type} [сумма] [{options_text}]</code>\n\n"
            f"🎯 <b>Пример:</b> <code>{game_type} 100 {options[0]}</code>\n\n"
            f"💰 <b>Выигрыш:</b> x{game['mult']}",
            parse_mode='HTML'
        )
        return
    
    try:
        bet_amount = int(parts[1])
        choice = parts[2].lower()
    except ValueError:
        await update.message.reply_text(f"{EMOJI['lose']} Сумма должна быть числом!", parse_mode='HTML')
        return
    
    if choice not in game['options']:
        valid = "/".join(game['options'].keys())
        await update.message.reply_text(f"{EMOJI['lose']} Доступные варианты: {valid}", parse_mode='HTML')
        return
    
    balance = db.get_balance(user.id)
    if bet_amount <= 0:
        await update.message.reply_text(f"{EMOJI['lose']} Ставка должна быть больше 0!", parse_mode='HTML')
        return
    
    if bet_amount > balance:
        await update.message.reply_text(
            f"{EMOJI['lose']} Недостаточно средств!\n💰 Баланс: {format_number(balance)} MS",
            parse_mode='HTML'
        )
        return
    
    # Списываем ставку
    db.update_balance(user.id, -bet_amount)
    db.update_stats(user.id, bet_amount)
    
    # Анимация
    msg = await update.message.reply_text(f"{game['emoji']} {game['desc']} 🔄", parse_mode='HTML')
    await asyncio.sleep(1.5)
    
    # Случайный результат
    result = random.choice(list(game['options'].values()))
    result_ru = None
    for ru, en in game['options'].items():
        if en == result:
            result_ru = ru
            break
    
    if game['options'][choice] == result:
        win_amount = int(bet_amount * game['mult'])
        db.update_balance(user.id, win_amount)
        db.update_stats(user.id, bet_amount, win_amount, True)
        new_balance = db.get_balance(user.id)
        
        await msg.edit_text(
            f"{EMOJI['win']} <b>ПОБЕДА В {game['name']}!</b> {EMOJI['party']}\n\n"
            f"🎲 <b>Ваш выбор:</b> {choice.upper()}\n"
            f"🎲 <b>Результат:</b> {result_ru.upper()}\n"
            f"{EMOJI['coin']} <b>+{format_number(win_amount)} MS</b> (x{game['mult']})\n\n"
            f"💰 <b>Баланс:</b> {format_number(new_balance)} MS",
            parse_mode='HTML',
            reply_markup=get_main_keyboard(user.id)
        )
    else:
        new_balance = db.get_balance(user.id)
        
        await msg.edit_text(
            f"{EMOJI['lose']} <b>ПРОИГРЫШ В {game['name']}!</b>\n\n"
            f"🎲 <b>Ваш выбор:</b> {choice.upper()}\n"
            f"🎲 <b>Результат:</b> {result_ru.upper()}\n"
            f"{EMOJI['coin']} <b>-{format_number(bet_amount)} MS</b>\n\n"
            f"💰 <b>Баланс:</b> {format_number(new_balance)} MS",
            parse_mode='HTML',
            reply_markup=get_main_keyboard(user.id)
        )

# ========== ИГРА БАШНЯ ==========
async def tower_game(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Игра Башня"""
    user = update.effective_user
    
    if db.is_banned(user.id):
        await update.message.reply_text(f"{EMOJI['ban']} Вы заблокированы!", parse_mode='HTML')
        return
    
    parts = update.message.text.split()
    
    if len(parts) < 2:
        multipliers_text = "\n".join([
            f"┌ Уровень 1: x1.5",
            f"├ Уровень 2: x2.2",
            f"├ Уровень 3: x3.5",
            f"├ Уровень 4: x5.5",
            f"├ Уровень 5: x8.5",
            f"├ Уровень 6: x13",
            f"├ Уровень 7: x20",
            f"└ Уровень 8: x100"
        ])
        
        await update.message.reply_text(
            f"{EMOJI['tower']} <b>ИГРА БАШНЯ</b> {EMOJI['tower']}\n\n"
            f"📝 <b>Формат:</b> <code>башня [сумма]</code>\n\n"
            f"🎯 <b>Пример:</b> <code>башня 1000</code>\n\n"
            f"📊 <b>Правила:</b>\n"
            f"┌ Выбирай уровень башни (1-8)\n"
            f"├ На каждом уровне сокровище или бомба\n"
            f"├ Найди сокровище — умножай ставку\n"
            f"└ Попади на бомбу — потеря ставки\n\n"
            f"💰 <b>Множители:</b>\n{multipliers_text}\n\n"
            f"{EMOJI['warning']} Можно забрать выигрыш в любой момент!",
            parse_mode='HTML'
        )
        return
    
    try:
        bet_amount = int(parts[1])
    except ValueError:
        await update.message.reply_text(f"{EMOJI['lose']} Сумма должна быть числом!", parse_mode='HTML')
        return
    
    if bet_amount <= 0:
        await update.message.reply_text(f"{EMOJI['lose']} Ставка должна быть больше 0!", parse_mode='HTML')
        return
    
    balance = db.get_balance(user.id)
    if bet_amount > balance:
        await update.message.reply_text(
            f"{EMOJI['lose']} Недостаточно средств!\n💰 Баланс: {format_number(balance)} MS",
            parse_mode='HTML'
        )
        return
    
    # Списываем ставку
    db.update_balance(user.id, -bet_amount)
    db.update_stats(user.id, bet_amount)
    
    # Создаем игру
    game_id = str(datetime.now().timestamp())
    
    # Генерируем бомбы (3 случайных уровня)
    bomb_levels = random.sample(range(1, 9), 3)
    
    multipliers = {1: 1.5, 2: 2.2, 3: 3.5, 4: 5.5, 5: 8.5, 6: 13, 7: 20, 8: 100}
    
    active_tower_games[game_id] = {
        'user_id': str(user.id),
        'bet_amount': bet_amount,
        'current_mult': 1.0,
        'current_level': 0,
        'bomb_levels': bomb_levels,
        'multipliers': multipliers,
        'status': 'active'
    }
    
    text = (
        f"{EMOJI['tower']} <b>ИГРА БАШНЯ</b> {EMOJI['tower']}\n\n"
        f"💰 <b>Ставка:</b> {format_number(bet_amount)} MS\n"
        f"📈 <b>Текущий множитель:</b> x1.0\n"
        f"💎 <b>Потенциальный выигрыш:</b> {format_number(bet_amount)} MS\n\n"
        f"{EMOJI['warning']} <b>Выбери уровень башни:</b>\n"
        f"┌ На 3 уровнях спрятаны бомбы!\n"
        f"└ На остальных — сокровища!\n\n"
        f"<i>Удачи, {user.first_name}!</i>"
    )
    
    await update.message.reply_text(
        text,
        parse_mode='HTML',
        reply_markup=get_tower_keyboard(game_id, 1)
    )

async def tower_step(update: Update, context: ContextTypes.DEFAULT_TYPE, game_id: str, level: int):
    """Обработка шага в башне"""
    query = update.callback_query
    user = query.from_user
    
    game = active_tower_games.get(game_id)
    if not game:
        await query.answer("❌ Игра не найдена!", show_alert=True)
        await query.edit_message_text(f"{EMOJI['lose']} Игра уже завершена!", parse_mode='HTML')
        return
    
    if game['user_id'] != str(user.id):
        await query.answer("❌ Это не твоя игра!", show_alert=True)
        return
    
    if game['status'] != 'active':
        await query.answer("❌ Игра уже завершена!", show_alert=True)
        return
    
    # Проверяем бомбу
    if level in game['bomb_levels']:
        game['status'] = 'finished'
        del active_tower_games[game_id]
        
        await query.edit_message_text(
            f"{EMOJI['crash']} <b>ВЗРЫВ БОМБЫ!</b> {EMOJI['crash']}\n\n"
            f"{EMOJI['tower']} Уровень {level} содержал бомбу!\n"
            f"{EMOJI['coin']} Ставка потеряна: {format_number(game['bet_amount'])} MS\n\n"
            f"💔 <b>Вы проиграли!</b>\n"
            f"<i>Попробуйте снова!</i>",
            parse_mode='HTML',
            reply_markup=get_main_keyboard(user.id)
        )
        return
    
    # Нашли сокровище
    game['current_level'] = level
    game['current_mult'] = game['multipliers'][level]
    current_win = int(game['bet_amount'] * game['current_mult'])
    
    # Проверяем полную победу
    if level == 8:
        win_amount = current_win
        db.update_balance(game['user_id'], win_amount)
        db.update_stats(game['user_id'], game['bet_amount'], win_amount, True)
        new_balance = db.get_balance(game['user_id'])
        
        del active_tower_games[game_id]
        
        await query.edit_message_text(
            f"{EMOJI['party']} <b>ПОЛНАЯ ПОБЕДА В БАШНЕ!</b> {EMOJI['party']}\n\n"
            f"{EMOJI['tower']} <b>Уровень {level}/8 пройден!</b>\n"
            f"✨ Вы нашли все сокровища!\n\n"
            f"💰 <b>Выигрыш:</b> x{game['current_mult']}\n"
            f"{EMOJI['coin']} <b>+{format_number(win_amount)} MS</b>\n\n"
            f"💰 <b>Баланс:</b> {format_number(new_balance)} MS",
            parse_mode='HTML',
            reply_markup=get_main_keyboard(user.id)
        )
        return
    
    # Показываем следующий уровень
    remaining_bombs = len([b for b in game['bomb_levels'] if b > level])
    
    text = (
        f"{EMOJI['win']} <b>Уровень {level} ПРОЙДЕН!</b> {EMOJI['magic']}\n\n"
        f"{EMOJI['tower']} Найдено сокровище!\n\n"
        f"💰 <b>Ставка:</b> {format_number(game['bet_amount'])} MS\n"
        f"📈 <b>Текущий множитель:</b> <b>x{game['current_mult']}</b>\n"
        f"💎 <b>Текущий выигрыш:</b> {format_number(current_win)} MS\n\n"
        f"{EMOJI['warning']} <b>Осталось бомб:</b> {remaining_bombs}\n\n"
        f"<i>Выбери следующий уровень или забери выигрыш!</i>"
    )
    
    await query.edit_message_text(
        text,
        parse_mode='HTML',
        reply_markup=get_tower_keyboard(game_id, level + 1)
    )

async def tower_cashout(update: Update, context: ContextTypes.DEFAULT_TYPE, game_id: str):
    """Забрать выигрыш в башне"""
    query = update.callback_query
    user = query.from_user
    
    game = active_tower_games.get(game_id)
    if not game:
        await query.answer("❌ Игра не найдена!", show_alert=True)
        return
    
    if game['user_id'] != str(user.id):
        await query.answer("❌ Это не твоя игра!", show_alert=True)
        return
    
    if game['status'] != 'active':
        await query.answer("❌ Игра уже завершена!", show_alert=True)
        return
    
    if game['current_level'] == 0:
        win_amount = game['bet_amount']
    else:
        win_amount = int(game['bet_amount'] * game['current_mult'])
    
    db.update_balance(game['user_id'], win_amount)
    if game['current_level'] > 0:
        db.update_stats(game['user_id'], game['bet_amount'], win_amount, True)
    new_balance = db.get_balance(game['user_id'])
    
    del active_tower_games[game_id]
    
    await query.edit_message_text(
        f"{EMOJI['win']} <b>ВЫ ЗАБРАЛИ ВЫИГРЫШ!</b> {EMOJI['coin']}\n\n"
        f"{EMOJI['tower']} <b>Уровней пройдено:</b> {game['current_level']}\n"
        f"📈 <b>Множитель:</b> x{game['current_mult']}\n"
        f"{EMOJI['coin']} <b>Выигрыш:</b> +{format_number(win_amount)} MS\n\n"
        f"💰 <b>Баланс:</b> {format_number(new_balance)} MS\n\n"
        f"🎉 <b>Поздравляем!</b>",
        parse_mode='HTML',
        reply_markup=get_main_keyboard(user.id)
    )

# ========== ИГРА КОСТИ (МУЛЬТИПЛЕЕР) ==========
async def create_dice_game(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Создание игры в кости"""
    user = update.effective_user
    
    if db.is_banned(user.id):
        await update.message.reply_text(f"{EMOJI['ban']} Вы заблокированы!", parse_mode='HTML')
        return
    
    parts = update.message.text.split()
    
    if len(parts) < 3:
        await update.message.reply_text(
            f"{EMOJI['dice']} <b>КОСТИ (МУЛЬТИПЛЕЕР)</b> {EMOJI['dice']}\n\n"
            f"📝 <b>Формат:</b> <code>кости [сумма] [игроки 2-8]</code>\n\n"
            f"🎯 <b>Примеры:</b>\n"
            f"┌ <code>кости 100 4</code>\n"
            f"└ <code>кости 500 6</code>\n\n"
            f"📊 <b>Правила:</b>\n"
            f"┌ Все игроки делают одинаковую ставку\n"
            f"├ Победитель забирает 95% банка\n"
            f"└ При ничьей — переброс\n\n"
            f"💰 <b>Комиссия:</b> 5%",
            parse_mode='HTML'
        )
        return
    
    try:
        bet_amount = int(parts[1])
        max_players = int(parts[2])
    except ValueError:
        await update.message.reply_text(f"{EMOJI['lose']} Сумма должна быть числом!", parse_mode='HTML')
        return
    
    if bet_amount <= 0:
        await update.message.reply_text(f"{EMOJI['lose']} Ставка должна быть больше 0!", parse_mode='HTML')
        return
    
    if max_players < 2 or max_players > 8:
        await update.message.reply_text(f"{EMOJI['lose']} Количество игроков: 2-8!", parse_mode='HTML')
        return
    
    balance = db.get_balance(user.id)
    if bet_amount > balance:
        await update.message.reply_text(
            f"{EMOJI['lose']} Недостаточно средств!\n💰 Баланс: {format_number(balance)} MS",
            parse_mode='HTML'
        )
        return
    
    # Списываем ставку с создателя
    db.update_balance(user.id, -bet_amount)
    
    game_id = str(datetime.now().timestamp())
    active_dice_games[game_id] = {
        'creator_id': str(user.id),
        'creator_name': user.first_name,
        'bet_amount': bet_amount,
        'max_players': max_players,
        'players': [{'id': str(user.id), 'name': user.first_name, 'bet': bet_amount}],
        'status': 'waiting',
        'created_at': datetime.now()
    }
    
    await show_dice_game(update, game_id, is_new=True)

async def show_dice_game(update, game_id: str, is_new: bool = False, callback_query=None):
    """Показать текущее состояние игры в кости"""
    game = active_dice_games.get(game_id)
    if not game:
        return
    
    current_players = len(game['players'])
    max_players = game['max_players']
    bet_amount = game['bet_amount']
    total_pool = bet_amount * current_players
    winner_takes = int(total_pool * 0.95)
    
    text = (
        f"{EMOJI['dice']} <b>ИГРА В КОСТИ</b> {EMOJI['dice']}\n\n"
        f"💰 <b>Ставка:</b> {format_number(bet_amount)} MS\n"
        f"👥 <b>Игроки:</b> {current_players}/{max_players}\n"
        f"🏆 <b>Банк:</b> {format_number(total_pool)} MS\n"
        f"🎯 <b>Выигрыш:</b> {format_number(winner_takes)} MS\n\n"
        f"<b>👤 Участники:</b>\n"
    )
    
    for i, player in enumerate(game['players'], 1):
        text += f"{i}. {player['name']} — {EMOJI['coin']} {format_number(player['bet'])} MS\n"
    
    text += f"\n⏳ <i>Ожидание игроков...</i>"
    
    user = update.effective_user if not callback_query else callback_query.from_user
    
    if game['creator_id'] == str(user.id) and current_players >= 2:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton(f"{EMOJI['dice']} Начать игру!", callback_data=f'dice_start_{game_id}'),
             InlineKeyboardButton(f"{EMOJI['cancel']} Отменить игру", callback_data=f'dice_cancel_game_{game_id}')],
            [InlineKeyboardButton(f"{EMOJI['cancel']} Назад", callback_data='back_to_main')]
        ])
    else:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton(f"{EMOJI['join']} Участвовать ({current_players}/{max_players})", callback_data=f'dice_join_{game_id}'),
             InlineKeyboardButton(f"{EMOJI['cancel']} Отменить ставку", callback_data=f'dice_cancel_{game_id}')],
            [InlineKeyboardButton(f"{EMOJI['cancel']} Назад", callback_data='back_to_main')]
        ])
    
    if is_new and hasattr(update, 'message'):
        await update.message.reply_text(text, parse_mode='HTML', reply_markup=keyboard)
    elif callback_query:
        await callback_query.edit_message_text(text, parse_mode='HTML', reply_markup=keyboard)

async def dice_join(update: Update, context: ContextTypes.DEFAULT_TYPE, game_id: str):
    """Присоединиться к игре в кости"""
    query = update.callback_query
    user = query.from_user
    
    if db.is_banned(user.id):
        await query.answer("❌ Вы заблокированы!", show_alert=True)
        return
    
    game = active_dice_games.get(game_id)
    if not game or game['status'] != 'waiting':
        await query.answer("❌ Игра недоступна!", show_alert=True)
        return
    
    for player in game['players']:
        if player['id'] == str(user.id):
            await query.answer("❌ Вы уже участвуете!", show_alert=True)
            return
    
    if len(game['players']) >= game['max_players']:
        await query.answer("❌ Игра заполнена!", show_alert=True)
        return
    
    balance = db.get_balance(user.id)
    if balance < game['bet_amount']:
        await query.answer(f"❌ Нужно {format_number(game['bet_amount'])} MS!", show_alert=True)
        return
    
    db.update_balance(user.id, -game['bet_amount'])
    game['players'].append({'id': str(user.id), 'name': user.first_name, 'bet': game['bet_amount']})
    
    await query.answer("✅ Вы присоединились!")
    await show_dice_game(update, game_id, callback_query=query)

async def dice_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE, game_id: str):
    """Отменить ставку в игре"""
    query = update.callback_query
    user = query.from_user
    
    game = active_dice_games.get(game_id)
    if not game or game['status'] != 'waiting':
        await query.answer("❌ Отменить нельзя!", show_alert=True)
        return
    
    player_index = None
    for i, player in enumerate(game['players']):
        if player['id'] == str(user.id):
            player_index = i
            break
    
    if player_index is None:
        await query.answer("❌ Вы не участвуете!", show_alert=True)
        return
    
    db.update_balance(user.id, game['players'][player_index]['bet'])
    game['players'].pop(player_index)
    
    if len(game['players']) == 0:
        del active_dice_games[game_id]
        await query.edit_message_text(f"{EMOJI['cancel']} Игра отменена", parse_mode='HTML')
        return
    
    if game['creator_id'] == str(user.id) and len(game['players']) > 0:
        game['creator_id'] = game['players'][0]['id']
        game['creator_name'] = game['players'][0]['name']
    
    await query.answer("✅ Вы вышли! Ставка возвращена.")
    await show_dice_game(update, game_id, callback_query=query)

async def dice_cancel_game(update: Update, context: ContextTypes.DEFAULT_TYPE, game_id: str):
    """Отменить игру (только создатель)"""
    query = update.callback_query
    user = query.from_user
    
    game = active_dice_games.get(game_id)
    if not game or game['creator_id'] != str(user.id):
        await query.answer("❌ Нельзя!", show_alert=True)
        return
    
    for player in game['players']:
        db.update_balance(player['id'], player['bet'])
    
    del active_dice_games[game_id]
    await query.edit_message_text(f"{EMOJI['cancel']} Игра отменена. Ставки возвращены.", parse_mode='HTML')

async def dice_start(update: Update, context: ContextTypes.DEFAULT_TYPE, game_id: str):
    """Начать игру в кости"""
    query = update.callback_query
    user = query.from_user
    
    game = active_dice_games.get(game_id)
    if not game or game['creator_id'] != str(user.id) or len(game['players']) < 2:
        await query.answer("❌ Нельзя начать!", show_alert=True)
        return
    
    game['status'] = 'playing'
    await query.edit_message_text(f"{EMOJI['dice']} <b>ИГРА НАЧАЛАСЬ!</b>\n\nБросаем кости...", parse_mode='HTML')
    await asyncio.sleep(1)
    
    # Бросаем кости
    results = []
    for player in game['players']:
        roll = random.randint(1, 6)
        results.append({'player': player, 'roll': roll})
    
    # Сортируем по убыванию
    results.sort(key=lambda x: x['roll'], reverse=True)
    
    # Проверяем ничью
    winner = results[0]
    ties = [r for r in results if r['roll'] == winner['roll']]
    
    if len(ties) > 1:
        # Переброс между победителями
        new_results = []
        for t in ties:
            new_roll = random.randint(1, 6)
            new_results.append({'player': t['player'], 'roll': new_roll})
        new_results.sort(key=lambda x: x['roll'], reverse=True)
        winner = new_results[0]
    
    total_pool = game['bet_amount'] * len(game['players'])
    win_amount = int(total_pool * 0.95)
    db.update_balance(winner['player']['id'], win_amount)
    db.update_stats(winner['player']['id'], game['bet_amount'], win_amount, True)
    
    # Показываем результаты
    results_text = "🎲 <b>РЕЗУЛЬТАТЫ БРОСКОВ:</b>\n\n"
    for r in results:
        medal = "🏆" if r['player']['id'] == winner['player']['id'] else "📌"
        results_text += f"{medal} {r['player']['name']}: <b>{r['roll']}</b>\n"
    
    results_text += f"\n{EMOJI['party']} <b>ПОБЕДИТЕЛЬ:</b> {winner['player']['name']}\n"
    results_text += f"{EMOJI['coin']} <b>Выигрыш:</b> {format_number(win_amount)} MS"
    
    del active_dice_games[game_id]
    
    await query.edit_message_text(
        results_text,
        parse_mode='HTML',
        reply_markup=get_main_keyboard(user.id)
    )

# ========== АДМИН-ФУНКЦИИ ==========
async def admin_give_coins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выдать монеты (админ)"""
    user = update.effective_user
    
    if not is_admin(user.id):
        await update.message.reply_text(f"{EMOJI['lose']} У вас нет прав!", parse_mode='HTML')
        return
    
    if not context.args or len(context.args) < 2:
        await update.message.reply_text(
            f"{EMOJI['admin']} <b>Выдать MS:</b>\n"
            f"<code>/give @username СУММА</code>\n\n"
            f"Пример: <code>/give @username 1000</code>",
            parse_mode='HTML'
        )
        return
    
    target = context.args[0]
    try:
        amount = int(context.args[1])
    except ValueError:
        await update.message.reply_text(f"{EMOJI['lose']} Сумма должна быть числом!", parse_mode='HTML')
        return
    
    target_id = None
    target_name = target
    users = db.get_all_users()
    
    for uid, data in users.items():
        if data.get('username') == target.replace('@', ''):
            target_id = uid
            target_name = data.get('first_name', target)
            break
        if uid == target:
            target_id = uid
            target_name = data.get('first_name', target)
            break
    
    if not target_id:
        await update.message.reply_text(f"{EMOJI['lose']} Игрок не найден!", parse_mode='HTML')
        return
    
    db.update_balance(target_id, amount)
    new_balance = db.get_balance(target_id)
    
    await update.message.reply_text(
        f"{EMOJI['admin']} <b>MS выданы!</b>\n\n"
        f"👤 <b>Игрок:</b> {target_name}\n"
        f"{EMOJI['coin']} <b>Сумма:</b> +{format_number(amount)} MS\n"
        f"💰 <b>Новый баланс:</b> {format_number(new_balance)} MS",
        parse_mode='HTML'
    )

async def admin_take_coins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Забрать монеты (админ)"""
    user = update.effective_user
    
    if not is_admin(user.id):
        await update.message.reply_text(f"{EMOJI['lose']} У вас нет прав!", parse_mode='HTML')
        return
    
    if not context.args or len(context.args) < 2:
        await update.message.reply_text(
            f"{EMOJI['admin']} <b>Забрать MS:</b>\n"
            f"<code>/take @username СУММА</code>\n\n"
            f"Пример: <code>/take @username 1000</code>",
            parse_mode='HTML'
        )
        return
    
    target = context.args[0]
    try:
        amount = int(context.args[1])
    except ValueError:
        await update.message.reply_text(f"{EMOJI['lose']} Сумма должна быть числом!", parse_mode='HTML')
        return
    
    target_id = None
    target_name = target
    users = db.get_all_users()
    
    for uid, data in users.items():
        if data.get('username') == target.replace('@', ''):
            target_id = uid
            target_name = data.get('first_name', target)
            break
        if uid == target:
            target_id = uid
            target_name = data.get('first_name', target)
            break
    
    if not target_id:
        await update.message.reply_text(f"{EMOJI['lose']} Игрок не найден!", parse_mode='HTML')
        return
    
    db.update_balance(target_id, -amount)
    new_balance = db.get_balance(target_id)
    
    await update.message.reply_text(
        f"{EMOJI['admin']} <b>MS забраны!</b>\n\n"
        f"👤 <b>Игрок:</b> {target_name}\n"
        f"{EMOJI['coin']} <b>Сумма:</b> -{format_number(amount)} MS\n"
        f"💰 <b>Новый баланс:</b> {format_number(new_balance)} MS",
        parse_mode='HTML'
    )

async def admin_ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Забанить игрока (админ)"""
    user = update.effective_user
    
    if not is_admin(user.id):
        await update.message.reply_text(f"{EMOJI['lose']} У вас нет прав!", parse_mode='HTML')
        return
    
    if not context.args:
        await update.message.reply_text(
            f"{EMOJI['admin']} <b>Забанить:</b>\n"
            f"<code>/ban @username</code>\n\n"
            f"Пример: <code>/ban @username</code>",
            parse_mode='HTML'
        )
        return
    
    target = context.args[0]
    target_id = None
    target_name = target
    users = db.get_all_users()
    
    for uid, data in users.items():
        if data.get('username') == target.replace('@', ''):
            target_id = uid
            target_name = data.get('first_name', target)
            break
        if uid == target:
            target_id = uid
            target_name = data.get('first_name', target)
            break
    
    if not target_id:
        await update.message.reply_text(f"{EMOJI['lose']} Игрок не найден!", parse_mode='HTML')
        return
    
    if db.ban_user(target_id):
        await update.message.reply_text(
            f"{EMOJI['ban']} <b>Игрок забанен!</b>\n\n"
            f"👤 {target_name}",
            parse_mode='HTML'
        )
    else:
        await update.message.reply_text(f"{EMOJI['lose']} Игрок уже в бане!", parse_mode='HTML')

async def admin_unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Разбанить игрока (админ)"""
    user = update.effective_user
    
    if not is_admin(user.id):
        await update.message.reply_text(f"{EMOJI['lose']} У вас нет прав!", parse_mode='HTML')
        return
    
    if not context.args:
        await update.message.reply_text(
            f"{EMOJI['admin']} <b>Разбанить:</b>\n"
            f"<code>/unban @username</code>\n\n"
            f"Пример: <code>/unban @username</code>",
            parse_mode='HTML'
        )
        return
    
    target = context.args[0]
    target_id = None
    target_name = target
    users = db.get_all_users()
    
    for uid, data in users.items():
        if data.get('username') == target.replace('@', ''):
            target_id = uid
            target_name = data.get('first_name', target)
            break
        if uid == target:
            target_id = uid
            target_name = data.get('first_name', target)
            break
    
    if not target_id:
        await update.message.reply_text(f"{EMOJI['lose']} Игрок не найден!", parse_mode='HTML')
        return
    
    if db.unban_user(target_id):
        await update.message.reply_text(
            f"{EMOJI['unban']} <b>Игрок разбанен!</b>\n\n"
            f"👤 {target_name}",
            parse_mode='HTML'
        )
    else:
        await update.message.reply_text(f"{EMOJI['lose']} Игрок не в бане!", parse_mode='HTML')

async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Статистика бота (админ)"""
    user = update.effective_user
    
    if not is_admin(user.id):
        await update.message.reply_text(f"{EMOJI['lose']} У вас нет прав!", parse_mode='HTML')
        return
    
    total_users = db.get_registered_count()
    banned_count = len(db.data["banned"])
    total_coins = sum(user_data.get('balance', 0) for user_data in db.data["users"].values())
    total_games = sum(user_data.get('games_played', 0) for user_data in db.data["users"].values())
    total_wins = sum(user_data.get('games_won', 0) for user_data in db.data["users"].values())
    win_rate = (total_wins / total_games * 100) if total_games > 0 else 0
    
    text = (
        f"{EMOJI['stats']} <b>СТАТИСТИКА БОТА</b> {EMOJI['stats']}\n\n"
        f"👥 <b>Всего игроков:</b> {total_users}\n"
        f"{EMOJI['ban']} <b>В бане:</b> {banned_count}\n"
        f"{EMOJI['coin']} <b>Всего MS в обороте:</b> {format_number(total_coins)}\n"
        f"💰 <b>Средний баланс:</b> {format_number(int(total_coins / max(1, total_users)))}\n\n"
        f"🎮 <b>Игровая статистика:</b>\n"
        f"┌ 📊 Всего игр: {total_games}\n"
        f"├ 🏆 Всего побед: {total_wins}\n"
        f"└ 📈 Общий винрейт: {win_rate:.1f}%\n\n"
        f"{EMOJI['fire']} <b>Версия бота:</b> {BOT_VERSION}"
    )
    
    await update.message.reply_text(text, parse_mode='HTML')

async def admin_bans(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Список забаненных (админ)"""
    user = update.effective_user
    
    if not is_admin(user.id):
        await update.message.reply_text(f"{EMOJI['lose']} У вас нет прав!", parse_mode='HTML')
        return
    
    if not db.data["banned"]:
        await update.message.reply_text(f"{EMOJI['unban']} Нет забаненных игроков.", parse_mode='HTML')
        return
    
    text = f"{EMOJI['ban']} <b>ЗАБАНЕННЫЕ ИГРОКИ</b>\n\n"
    for uid in db.data["banned"]:
        user_data = db.get_user_info(uid)
        if user_data:
            name = user_data.get('first_name', f'ID: {uid}')
            text += f"• {name}\n"
    
    await update.message.reply_text(text, parse_mode='HTML')

# ========== ОБРАБОТЧИК КНОПОК ==========
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка нажатий на кнопки"""
    query = update.callback_query
    await query.answer()
    user = query.from_user
    
    if db.is_banned(user.id):
        await query.edit_message_text(f"{EMOJI['ban']} Вы заблокированы!", parse_mode='HTML')
        return
    
    data = query.data
    
    # ===== ИНФО КНОПКИ =====
    if data == 'balance':
        user_data = db.get_user(user.id)
        games_played = user_data.get('games_played', 0)
        games_won = user_data.get('games_won', 0)
        win_rate = (games_won / games_played * 100) if games_played > 0 else 0
        
        text = (
            f"{EMOJI['stats']} <b>ПРОФИЛЬ</b> {EMOJI['stats']}\n\n"
            f"👤 <b>Имя:</b> {user.first_name}\n"
            f"🆔 <b>ID:</b> <code>{user.id}</code>\n\n"
            f"{EMOJI['coin']} <b>Баланс:</b> {format_number(db.get_balance(user.id))} MS\n\n"
            f"📊 <b>Статистика:</b>\n"
            f"├ Игр: {games_played}\n"
            f"├ Побед: {games_won}\n"
            f"└ Винрейт: {win_rate:.1f}%\n\n"
            f"<i>Используй /bonus для получения бонуса!</i>"
        )
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_main_keyboard(user.id))
    
    elif data == 'bonus':
        user_data = db.get_user(user.id)
        last_bonus = user_data.get('last_bonus', 0)
        current_time = datetime.now().timestamp()
        
        if current_time - last_bonus < BONUS_COOLDOWN:
            remaining = BONUS_COOLDOWN - (current_time - last_bonus)
            minutes = int(remaining // 60)
            seconds = int(remaining % 60)
            text = (
                f"{EMOJI['warning']} <b>Бонус уже получен!</b>\n\n"
                f"⏰ Следующий через: {minutes} мин {seconds} сек\n\n"
                f"{EMOJI['coin']} Бонус: +2500 MS"
            )
            await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_main_keyboard(user.id))
            return
        
        db.update_balance(user.id, 2500)
        user_data['last_bonus'] = current_time
        db.save_data()
        balance = db.get_balance(user.id)
        
        text = (
            f"{EMOJI['bonus']} <b>БОНУС ПОЛУЧЕН!</b> {EMOJI['bonus']}\n\n"
            f"{EMOJI['coin']} <b>+2500 MS</b>\n"
            f"💰 <b>Баланс:</b> {format_number(balance)} MS\n\n"
            f"⏰ Следующий бонус через 1 час"
        )
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_main_keyboard(user.id))
    
    elif data == 'profile':
        user_data = db.get_user(user.id)
        games_played = user_data.get('games_played', 0)
        games_won = user_data.get('games_won', 0)
        win_rate = (games_won / games_played * 100) if games_played > 0 else 0
        total_bet = user_data.get('total_bet', 0)
        total_win = user_data.get('total_win', 0)
        
        text = (
            f"{EMOJI['stats']} <b>ВАШ ПРОФИЛЬ</b> {EMOJI['stats']}\n\n"
            f"👤 <b>Имя:</b> {user.first_name}\n"
            f"🆔 <b>ID:</b> <code>{user.id}</code>\n\n"
            f"{EMOJI['coin']} <b>Баланс:</b> {format_number(db.get_balance(user.id))} MS\n\n"
            f"📊 <b>ИГРОВАЯ СТАТИСТИКА:</b>\n"
            f"┌ 🎮 Сыграно игр: {games_played}\n"
            f"├ 🏆 Побед: {games_won}\n"
            f"├ 📈 Винрейт: {win_rate:.1f}%\n"
            f"├ 💰 Всего поставлено: {format_number(total_bet)} MS\n"
            f"└ 🎁 Всего выиграно: {format_number(total_win)} MS\n\n"
            f"<i>Продолжай играть и повышай свой рейтинг!</i>"
        )
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_main_keyboard(user.id))
    
    elif data == 'help_info':
        help_text = (
            f"{EMOJI['info']} <b>ПОМОЩЬ ПО БОТУ</b> {EMOJI['info']}\n\n"
            f"<b>📝 ДОСТУПНЫЕ КОМАНДЫ:</b>\n"
            f"┌ /start — Главное меню\n"
            f"├ /balance — Проверить баланс\n"
            f"├ /bonus — Получить бонус\n"
            f"├ /top — Топ 15 богатых\n"
            f"└ /help — Эта справка\n\n"
            f"<b>🎲 КАК ИГРАТЬ:</b>\n"
            f"Просто отправь команду с игрой в чат!\n"
            f"Пример: <code>дартс 100 красное</code>\n\n"
            f"{EMOJI['support']} <b>Поддержка:</b> @{SUPPORT_USERNAME}"
        )
        await query.edit_message_text(help_text, parse_mode='HTML', reply_markup=get_main_keyboard(user.id))
    
    elif data == 'darts_info':
        text = (
            f"{EMOJI['dart']} <b>ДАРТС</b> {EMOJI['dart']}\n\n"
            f"📝 <b>Формат:</b> <code>дартс [сумма] [цвет]</code>\n\n"
            f"<b>🎯 Цвета и множители:</b>\n"
            f"┌ 🔴 <b>Красное</b> — x2.05\n"
            f"├ ⚪ <b>Белое</b> — x2.05\n"
            f"└ 🟡 <b>Центр</b> — x3.1\n\n"
            f"<b>📊 Вероятности:</b>\n"
            f"┌ Красное: 40%\n"
            f"├ Белое: 40%\n"
            f"└ Центр: 20%\n\n"
            f"<i>Пример: <code>дартс 500 центр</code></i>"
        )
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_main_keyboard(user.id))
    
    elif data == 'dice_info':
        text = (
            f"{EMOJI['dice']} <b>КОСТИ (МУЛЬТИПЛЕЕР)</b> {EMOJI['dice']}\n\n"
            f"📝 <b>Формат:</b> <code>кости [сумма] [игроки 2-8]</code>\n\n"
            f"<b>📊 Правила:</b>\n"
            f"┌ Все игроки делают одинаковую ставку\n"
            f"├ Победитель определяется по наибольшему числу\n"
            f"├ При ничьей — переброс между победителями\n"
            f"└ Победитель забирает 95% банка\n\n"
            f"💰 <b>Комиссия:</b> 5%\n"
            f"<i>Пример: <code>кости 1000 4</code></i>"
        )
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_main_keyboard(user.id))
    
    elif data == 'tower_info':
        multipliers_text = "\n".join([
            f"┌ Уровень 1: x1.5",
            f"├ Уровень 2: x2.2",
            f"├ Уровень 3: x3.5",
            f"├ Уровень 4: x5.5",
            f"├ Уровень 5: x8.5",
            f"├ Уровень 6: x13",
            f"├ Уровень 7: x20",
            f"└ Уровень 8: x100"
        ])
        
        text = (
            f"{EMOJI['tower']} <b>БАШНЯ</b> {EMOJI['tower']}\n\n"
            f"📝 <b>Формат:</b> <code>башня [сумма]</code>\n\n"
            f"<b>📊 Правила:</b>\n"
            f"┌ Выбирай уровень башни (1-8)\n"
            f"├ На каждом уровне сокровище или бомба\n"
            f"├ Найди сокровище — умножай ставку\n"
            f"└ Попади на бомбу — потеря ставки\n\n"
            f"<b>💰 Множители:</b>\n{multipliers_text}\n\n"
            f"<i>Можно забрать выигрыш в любой момент!</i>\n"
            f"Пример: <code>башня 1000</code>"
        )
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_main_keyboard(user.id))
    
    elif data == 'games50_info':
        text = f"{EMOJI['coinflip']} <b>ИГРЫ 50/50 (x2.0)</b> {EMOJI['coinflip']}\n\n"
        for g in GAMES_50:
            text += f"<b>{GAMES_50[g]['emoji']} {GAMES_50[g]['name']}:</b> {GAMES_50[g]['desc']}\n"
        text += f"\n📝 <b>Формат:</b> <code>[игра] [сумма] [выбор]</code>\n"
        text += f"<i>Пример: <code>монетка 100 орёл</code></i>"
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_main_keyboard(user.id))
    
    elif data == 'top15':
        users = db.get_top_users(15)
        
        if not users:
            await query.edit_message_text(f"{EMOJI['stats']} Нет игроков в топе!", parse_mode='HTML', reply_markup=get_main_keyboard(user.id))
            return
        
        text = f"{EMOJI['top']} <b>ТОП 15 БОГАТЫХ ИГРОКОВ</b> {EMOJI['top']}\n\n"
        
        medals = ["🥇", "🥈", "🥉", "📌", "📌", "📌", "📌", "📌", "📌", "📌", "📌", "📌", "📌", "📌", "📌"]
        
        for i, (uid, data_user) in enumerate(users):
            name = data_user.get('first_name', f'Игрок{uid[:6]}')
            balance = data_user.get('balance', 0)
            medal = medals[i] if i < len(medals) else "📍"
            text += f"{medal} <b>{i+1}.</b> {name[:20]} — {EMOJI['coin']} {format_number(balance)} MS\n"
        
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_main_keyboard(user.id))
    
    elif data == 'admin_panel':
        if not is_admin(user.id):
            await query.edit_message_text(f"{EMOJI['lose']} Нет прав!", parse_mode='HTML')
            return
        await query.edit_message_text(
            f"{EMOJI['admin']} <b>АДМИН ПАНЕЛЬ</b> {EMOJI['admin']}\n\n"
            f"👑 Добро пожаловать, {user.first_name}!\n"
            f"Выберите действие:",
            parse_mode='HTML',
            reply_markup=get_admin_panel_keyboard()
        )
    
    elif data == 'back_to_main':
        await query.edit_message_text(
            f"{EMOJI['star']} <b>ГЛАВНОЕ МЕНЮ</b> {EMOJI['star']}\n\n"
            f"👤 {user.first_name}\n"
            f"💰 Баланс: {format_number(db.get_balance(user.id))} MS",
            parse_mode='HTML',
            reply_markup=get_main_keyboard(user.id)
        )
    
    # ===== АДМИН КНОПКИ =====
    elif data == 'admin_give':
        await query.edit_message_text(
            f"{EMOJI['admin']} <b>Выдача MS</b>\n\n"
            f"Используй команду:\n"
            f"<code>/give @username СУММА</code>\n\n"
            f"Пример: <code>/give @username 5000</code>",
            parse_mode='HTML',
            reply_markup=get_admin_panel_keyboard()
        )
    elif data == 'admin_take':
        await query.edit_message_text(
            f"{EMOJI['admin']} <b>Забор MS</b>\n\n"
            f"Используй команду:\n"
            f"<code>/take @username СУММА</code>\n\n"
            f"Пример: <code>/take @username 5000</code>",
            parse_mode='HTML',
            reply_markup=get_admin_panel_keyboard()
        )
    elif data == 'admin_ban':
        await query.edit_message_text(
            f"{EMOJI['admin']} <b>Бан игрока</b>\n\n"
            f"Используй команду:\n"
            f"<code>/ban @username</code>\n\n"
            f"Пример: <code>/ban @username</code>",
            parse_mode='HTML',
            reply_markup=get_admin_panel_keyboard()
        )
    elif data == 'admin_unban':
        await query.edit_message_text(
            f"{EMOJI['admin']} <b>Разбан игрока</b>\n\n"
            f"Используй команду:\n"
            f"<code>/unban @username</code>\n\n"
            f"Пример: <code>/unban @username</code>",
            parse_mode='HTML',
            reply_markup=get_admin_panel_keyboard()
        )
    elif data == 'admin_stats':
        total_users = db.get_registered_count()
        banned_count = len(db.data["banned"])
        total_coins = sum(u.get('balance', 0) for u in db.data["users"].values())
        total_games = sum(u.get('games_played', 0) for u in db.data["users"].values())
        total_wins = sum(u.get('games_won', 0) for u in db.data["users"].values())
        win_rate = (total_wins / total_games * 100) if total_games > 0 else 0
        
        text = (
            f"{EMOJI['stats']} <b>СТАТИСТИКА БОТА</b>\n\n"
            f"👥 Игроков: {total_users}\n"
            f"{EMOJI['ban']} В бане: {banned_count}\n"
            f"{EMOJI['coin']} Всего MS: {format_number(total_coins)}\n"
            f"💰 Средний баланс: {format_number(int(total_coins / max(1, total_users)))}\n\n"
            f"🎮 Игр сыграно: {total_games}\n"
            f"🏆 Побед: {total_wins}\n"
            f"📈 Винрейт: {win_rate:.1f}%\n\n"
            f"🔥 Версия: {BOT_VERSION}"
        )
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_admin_panel_keyboard())
    elif data == 'admin_bans':
        if not db.data["banned"]:
            await query.edit_message_text(f"{EMOJI['unban']} Нет забаненных игроков.", parse_mode='HTML', reply_markup=get_admin_panel_keyboard())
            return
        
        text = f"{EMOJI['ban']} <b>ЗАБАНЕННЫЕ ИГРОКИ</b>\n\n"
        for uid in db.data["banned"]:
            user_data = db.get_user_info(uid)
            if user_data:
                name = user_data.get('first_name', f'ID: {uid}')
                text += f"• {name}\n"
        
        await query.edit_message_text(text, parse_mode='HTML', reply_markup=get_admin_panel_keyboard())
    
    # ===== ИГРЫ В КОСТИ =====
    elif data.startswith('dice_join_'):
        game_id = data.replace('dice_join_', '')
        await dice_join(update, context, game_id)
    elif data.startswith('dice_cancel_'):
        game_id = data.replace('dice_cancel_', '')
        await dice_cancel(update, context, game_id)
    elif data.startswith('dice_cancel_game_'):
        game_id = data.replace('dice_cancel_game_', '')
        await dice_cancel_game(update, context, game_id)
    elif data.startswith('dice_start_'):
        game_id = data.replace('dice_start_', '')
        await dice_start(update, context, game_id)
    
    # ===== БАШНЯ =====
    elif data.startswith('tower_step_'):
        parts = data.split('_')
        game_id = parts[2]
        level = parts[3]
        await tower_step(update, context, game_id, int(level))
    elif data.startswith('tower_cashout_'):
        game_id = data.replace('tower_cashout_', '')
        await tower_cashout(update, context, game_id)

# ========== ТЕКСТОВЫЙ ХЕНДЛЕР ==========
async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка текстовых сообщений"""
    user = update.effective_user
    
    if db.is_banned(user.id):
        await update.message.reply_text(f"{EMOJI['ban']} Вы заблокированы!", parse_mode='HTML')
        return
    
    text = update.message.text.lower().strip()
    
    # Команды без /
    if text in ['помощь', 'help', 'хелп']:
        await help_command(update, context)
    elif text in ['топ', 'top', 'топ15', 'top15', 'топ 15']:
        await top15_command(update, context)
    elif text in ['баланс', 'balance', 'б', 'b']:
        await balance_command(update, context)
    elif text in ['бонус', 'bonus']:
        await bonus_command(update, context)
    elif text.startswith('дать'):
        await transfer_coins(update, context)
    elif text.startswith('дартс'):
        await darts_game(update, context)
    elif text.startswith('кубик'):
        await dice_game(update, context)
    elif text.startswith('башня'):
        await tower_game(update, context)
    elif text.startswith('кости'):
        await create_dice_game(update, context)
    elif text.startswith('монетка'):
        await game50_handler(update, context, 'монетка')
    elif text.startswith('дуэль'):
        await game50_handler(update, context, 'дуэль')
    elif text.startswith('гонки'):
        await game50_handler(update, context, 'гонки')
    elif text.startswith('карта'):
        await game50_handler(update, context, 'карта')
    elif text.startswith('кристалл'):
        await game50_handler(update, context, 'кристалл')

# ========== ЗАПУСК ==========
def main():
    """Запуск бота"""
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Команды
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("balance", balance_command))
    application.add_handler(CommandHandler("bonus", bonus_command))
    application.add_handler(CommandHandler("top", top15_command))
    
    # Админ команды
    application.add_handler(CommandHandler("give", admin_give_coins))
    application.add_handler(CommandHandler("take", admin_take_coins))
    application.add_handler(CommandHandler("ban", admin_ban))
    application.add_handler(CommandHandler("unban", admin_unban))
    application.add_handler(CommandHandler("stats", admin_stats))
    application.add_handler(CommandHandler("bans", admin_bans))
    
    # Обработчики
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    application.add_handler(CallbackQueryHandler(button_handler))
    
    # Запуск
    print("=" * 50)
    print(f"🤖 {BOT_NAME} v{BOT_VERSION} ЗАПУЩЕН!")
    print("=" * 50)
    print(f"👑 Админы: {ADMIN_IDS}")
    print(f"💎 Валюта: MS")
    print(f"🎯 Дартс: x2.05 / x3.1")
    print(f"🎲 Кости: мультиплеер (2-8 игроков)")
    print(f"🎲 Кубик: >3 / <3 (x2.1)")
    print(f"🗼 Башня: множители до x100")
    print(f"🎮 5 игр 50/50: x2.0")
    print(f"🎁 Бонус: 2500 MS в час")
    print(f"🆘 Поддержка: @{SUPPORT_USERNAME}")
    print(f"📢 Канал: @{CHANNEL_USERNAME}")
    print(f"💬 Чат: @{CHAT_USERNAME}")
    print("=" * 50)
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
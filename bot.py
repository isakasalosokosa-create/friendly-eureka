import asyncio
import logging
import time
import os
from datetime import datetime
from typing import Dict, Optional
import random

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, FSInputFile
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter, TelegramForbiddenError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext

# --- КОНФИГ ---
TOKEN = "8631725881:AAFW8uvcgs5gWxsnHNv-z_ybj3EN_GeKw1U"
CHANNEL_LINK = "https://t.me/themeloveee"
MANAGER_USERNAME = "elbukaevaa"
BOT_NAME = "CheatingVip"

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- Состояния FSM ---
class OrderStates(StatesGroup):
    choosing_platform = State()
    choosing_quantity = State()
    waiting_custom_quantity = State()

# --- Инициализация бота ---
storage = MemoryStorage()
bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=storage)

# --- Статистика бота ---
stats = {
    'total_users': 0,
    'total_orders': 0,
    'users_data': {}
}

# --- ЖЕСТКИЙ ОБРАБОТЧИК ДЛЯ ОБНОВЛЕНИЯ СТАТИСТИКИ ---
def update_stats(user_id: int, action: str):
    try:
        if user_id not in stats['users_data']:
            stats['total_users'] += 1
            stats['users_data'][user_id] = {
                'first_seen': datetime.now(),
                'orders': 0
            }
        
        if action == 'order':
            stats['total_orders'] += 1
            stats['users_data'][user_id]['orders'] += 1
    except Exception as e:
        logger.error(f"Ошибка обновления статистики: {e}")

# --- ЖЕСТКИЙ ОБРАБОТЧИК ДЛЯ БЕЗОПАСНОГО РЕДАКТИРОВАНИЯ СООБЩЕНИЙ ---
async def safe_edit_message(message: types.Message, text: str, reply_markup: InlineKeyboardMarkup = None, max_retries: int = 3):
    for attempt in range(max_retries):
        try:
            await message.edit_text(text, reply_markup=reply_markup)
            return True
        except TelegramBadRequest as e:
            if "message is not modified" in str(e):
                return True
            logger.warning(f"Bad request attempt {attempt + 1}: {e}")
            if attempt == max_retries - 1:
                return False
        except TelegramRetryAfter as e:
            wait_time = e.retry_after
            logger.warning(f"Flood wait {wait_time}s, attempt {attempt + 1}")
            await asyncio.sleep(wait_time)
        except Exception as e:
            logger.error(f"Error editing message attempt {attempt + 1}: {e}")
            if attempt == max_retries - 1:
                return False
            await asyncio.sleep(1)
    return False

# --- ЖЕСТКИЙ ОБРАБОТЧИК ДЛЯ БЕЗОПАСНОЙ ОТПРАВКИ СООБЩЕНИЙ ---
async def safe_send_message(chat_id: int, text: str = None, photo: FSInputFile = None, caption: str = None, 
                           reply_markup: InlineKeyboardMarkup = None, max_retries: int = 3):
    for attempt in range(max_retries):
        try:
            if photo:
                if caption:
                    return await bot.send_photo(chat_id, photo, caption=caption, reply_markup=reply_markup)
                else:
                    return await bot.send_photo(chat_id, photo, reply_markup=reply_markup)
            else:
                return await bot.send_message(chat_id, text, reply_markup=reply_markup)
        except TelegramRetryAfter as e:
            wait_time = e.retry_after
            logger.warning(f"Flood wait {wait_time}s, attempt {attempt + 1}")
            await asyncio.sleep(wait_time)
        except Exception as e:
            logger.error(f"Error sending message attempt {attempt + 1}: {e}")
            if attempt == max_retries - 1:
                return None
            await asyncio.sleep(1)
    return None

# --- ЖЕСТКИЙ ОБРАБОТЧИК ДЛЯ УДАЛЕНИЯ СООБЩЕНИЙ ---
async def safe_delete_message(message: types.Message, max_retries: int = 2):
    for attempt in range(max_retries):
        try:
            await message.delete()
            return True
        except Exception as e:
            logger.error(f"Error deleting message attempt {attempt + 1}: {e}")
            if attempt == max_retries - 1:
                return False
            await asyncio.sleep(0.5)
    return False

# --- ЖЕСТКАЯ АНИМАЦИЯ ЗАГРУЗКИ ---
async def show_loading(callback_query: CallbackQuery, action_type: str = None, platform: str = None, quantity: str = None):
    frames = [
        "🔥 <b>ЗАГРУЗКА</b> 🔥\n[          ] 0%\n<i>Подготовка...</i>",
        "🔥 <b>ЗАГРУЗКА</b> 🔥\n[█         ] 15%\n<i>Активация...</i>",
        "🔥 <b>ЗАГРУЗКА</b> 🔥\n[███       ] 30%\n<i>Настройка...</i>",
        "🔥 <b>ЗАГРУЗКА</b> 🔥\n[█████     ] 50%\n<i>Калибровка...</i>",
        "🔥 <b>ЗАГРУЗКА</b> 🔥\n[███████   ] 70%\n<i>Подготовка результата...</i>",
        "🔥 <b>ЗАГРУЗКА</b> 🔥\n[█████████ ] 90%\n<i>Финализация...</i>",
        "🔥 <b>ЗАГРУЗКА</b> 🔥\n[██████████] 100%\n<i>✅ ГОТОВО!</i>"
    ]
    
    # Жесткая анимация с обработкой ошибок
    for frame in frames:
        try:
            await safe_edit_message(callback_query.message, frame)
            await asyncio.sleep(0.3)
        except:
            pass
    
    if action_type == 'channel':
        text = "✅ <b>ГОТОВО!</b>\n\n👇 Нажми кнопку, чтобы перейти в наш канал:"
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 ПЕРЕЙТИ В КАНАЛ 📢", url=CHANNEL_LINK)],
            [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_start")]
        ])
        await safe_edit_message(callback_query.message, text, markup)
    
    elif action_type == 'buy' and platform and quantity:
        update_stats(callback_query.from_user.id, 'order')
        
        copy_text = f"Вы выбрали {quantity} подписчиков для {platform.upper()}"
        text = f"✅ <b>ЗАКАЗ СФОРМИРОВАН!</b>\n\n📱 Платформа: <b>{platform.upper()}</b>\n👥 Количество: <b>{quantity}</b> подписчиков\n\n<b>👇 Скопируйте текст нажав на него:</b>\n<code>{copy_text}</code>\n\n👇 Затем нажмите кнопку чтобы связаться с менеджером:"
        
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="💬 НАПИСАТЬ МЕНЕДЖЕРУ", url=f"https://t.me/{MANAGER_USERNAME}")],
            [InlineKeyboardButton(text="◀️ НАЗАД В МЕНЮ", callback_data="back_to_start")]
        ])
        
        await safe_edit_message(callback_query.message, text, markup)

# --- КЛАВИАТУРЫ ---
def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 ПЕРЕХОД В КАНАЛ 🚀", callback_data="show_loading_and_channel")],
        [InlineKeyboardButton(text="💎 КУПИТЬ ПОДПИСЧИКОВ 💎", callback_data="show_platforms")],
        [InlineKeyboardButton(text="📊 СТАТИСТИКА БОТА 📊", callback_data="show_stats")],
        [InlineKeyboardButton(text="🛡️ ГАРАНТИЯ", callback_data="show_guarantee")],
        [InlineKeyboardButton(text="👨‍💼 СВЯЗЬ С МЕНЕДЖЕРОМ 👨‍💼", url=f"https://t.me/{MANAGER_USERNAME}")]
    ])

def platforms_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📷 INSTAGRAM", callback_data="platform_instagram"),
            InlineKeyboardButton(text="🎵 TIKTOK", callback_data="platform_tiktok")
        ],
        [
            InlineKeyboardButton(text="✈️ TELEGRAM", callback_data="platform_telegram"),
            InlineKeyboardButton(text="▶️ YOUTUBE", callback_data="platform_youtube")
        ],
        [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_start")]
    ])

def quantity_keyboard(platform: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="100 👥", callback_data=f"qty_{platform}:100"),
            InlineKeyboardButton(text="500 👥", callback_data=f"qty_{platform}:500"),
            InlineKeyboardButton(text="1000 👥", callback_data=f"qty_{platform}:1000")
        ],
        [
            InlineKeyboardButton(text="2500 👥", callback_data=f"qty_{platform}:2500"),
            InlineKeyboardButton(text="5000 👥", callback_data=f"qty_{platform}:5000")
        ],
        [InlineKeyboardButton(text="✏️ ВЫБРАТЬ СВОЕ", callback_data=f"custom_qty_{platform}")],
        [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="show_platforms")]
    ])

# --- ЖЕСТКИЙ ОБРАБОТЧИК /start ---
@dp.message(Command("start"))
async def send_welcome(message: types.Message, state: FSMContext):
    try:
        user_id = message.from_user.id
        username = message.from_user.first_name
        
        # Жесткая очистка состояния
        await state.clear()
        update_stats(user_id, 'start')
        
        welcome_text = (
            f"🔥<b>добро пожаловать в {BOT_NAME}</b>🔥\n\n"
            f"————————————————\n"
            f"|— 🚀быстрая накрутка\n"
            f"|— 🌐быстрый менеджер\n"
            f"|— 🔥быстрый старт\n"
            f"|— 🛍️дешёвые цены\n"
            f"————————————————\n"
            f"👇<b>выбери свое</b>👇"
        )
        
        # Пытаемся отправить с картинкой
        if os.path.exists("Start.jpg"):
            photo = FSInputFile("Start.jpg")
            await safe_send_message(message.chat.id, photo=photo, caption=welcome_text, reply_markup=main_menu())
        else:
            await safe_send_message(message.chat.id, text=welcome_text, reply_markup=main_menu())
            
    except Exception as e:
        logger.error(f"CRITICAL ERROR in start: {e}")
        await safe_send_message(message.chat.id, text="⚠️ Ошибка запуска. Попробуйте позже.")

# --- ЖЕСТКИЙ ОБРАБОТЧИК ГАРАНТИИ ---
@dp.callback_query(F.data == "show_guarantee")
async def show_guarantee(callback_query: CallbackQuery, state: FSMContext):
    try:
        await state.clear()
        
        text = (
            "🙍‍♂️<b>за подпишиков не отвечаем</b>🙍‍♂️\n"
            "🛍️<b>дешево</b>\n"
            "🌐<b>быстро</b>\n"
            "💬<b>четко</b>"
        )
        
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_start")]
        ])
        
        if os.path.exists("garant.jpg"):
            photo = FSInputFile("garant.jpg")
            await callback_query.message.delete()
            await safe_send_message(callback_query.message.chat.id, photo=photo, caption=text, reply_markup=markup)
        else:
            await safe_edit_message(callback_query.message, text, markup)
            
    except Exception as e:
        logger.error(f"Error in guarantee: {e}")
        await safe_edit_message(callback_query.message, "⚠️ Ошибка", main_menu())
    
    await callback_query.answer()

# --- ЖЕСТКИЙ ОБРАБОТЧИК СТАТИСТИКИ ---
@dp.callback_query(F.data == "show_stats")
async def show_statistics(callback_query: CallbackQuery, state: FSMContext):
    try:
        await state.clear()
        
        total_users = stats['total_users']
        total_orders = stats['total_orders']
        
        stats_text = (
            f"📊 <b>СТАТИСТИКА {BOT_NAME}</b> 📊\n\n"
            f"👥 <b>Всего пользователей:</b> {total_users}\n"
            f"💰 <b>Всего заказов:</b> {total_orders}\n"
            f"⭐ <b>Активность:</b> Высокая\n\n"
            f"🔥 <i>Бот работает стабильно!</i>"
        )
        
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 ОБНОВИТЬ", callback_data="show_stats")],
            [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_start")]
        ])
        
        await safe_edit_message(callback_query.message, stats_text, markup)
        
    except Exception as e:
        logger.error(f"Error in statistics: {e}")
        await safe_edit_message(callback_query.message, "⚠️ Ошибка статистики", main_menu())
    
    await callback_query.answer()

# --- ЖЕСТКИЙ ОБРАБОТЧИК ПЕРЕХОДА В КАНАЛ ---
@dp.callback_query(F.data == "show_loading_and_channel")
async def handle_channel_loading(callback_query: CallbackQuery, state: FSMContext):
    try:
        await state.clear()
        
        try:
            await callback_query.message.edit_reply_markup(reply_markup=None)
        except:
            pass
        
        asyncio.create_task(show_loading(callback_query, 'channel'))
        
    except Exception as e:
        logger.error(f"Error in channel loading: {e}")
        await safe_edit_message(callback_query.message, "⚠️ Ошибка", main_menu())
    
    await callback_query.answer()

# --- ЖЕСТКИЙ ОБРАБОТЧИК ВЫБОРА ПЛАТФОРМЫ ---
@dp.callback_query(F.data == "show_platforms")
async def show_platforms(callback_query: CallbackQuery, state: FSMContext):
    try:
        await state.set_state(OrderStates.choosing_platform)
        
        text = "📌 <b>ВЫБЕРИ ПЛАТФОРМУ:</b>"
        
        if os.path.exists("kol.jpg"):
            photo = FSInputFile("kol.jpg")
            await callback_query.message.delete()
            await safe_send_message(callback_query.message.chat.id, photo=photo, caption=text, reply_markup=platforms_keyboard())
        else:
            await safe_edit_message(callback_query.message, text, platforms_keyboard())
            
    except Exception as e:
        logger.error(f"Error in show_platforms: {e}")
        await safe_edit_message(callback_query.message, "⚠️ Ошибка", main_menu())
    
    await callback_query.answer()

# --- ЖЕСТКИЙ ОБРАБОТЧИК ВЫБОРА ПЛАТФОРМЫ (ИЗ СОСТОЯНИЯ) ---
@dp.callback_query(OrderStates.choosing_platform, F.data.startswith("platform_"))
async def handle_platform(callback_query: CallbackQuery, state: FSMContext):
    try:
        platform = callback_query.data.split("_")[1]
        
        await state.update_data(platform=platform)
        await state.set_state(OrderStates.choosing_quantity)
        
        text = f"✅ ВЫБРАНО: <b>{platform.upper()}</b>\n\n📊 <b>ВЫБЕРИ КОЛИЧЕСТВО ПОДПИСЧИКОВ:</b>"
        
        await safe_edit_message(callback_query.message, text, quantity_keyboard(platform))
        
    except Exception as e:
        logger.error(f"Error in handle_platform: {e}")
        await safe_edit_message(callback_query.message, "⚠️ Ошибка", platforms_keyboard())
    
    await callback_query.answer()

# --- ЖЕСТКИЙ ОБРАБОТЧИК ВЫБОРА КОЛИЧЕСТВА ---
@dp.callback_query(OrderStates.choosing_quantity, F.data.startswith("qty_"))
async def handle_quantity_button(callback_query: CallbackQuery, state: FSMContext):
    try:
        data = callback_query.data.replace("qty_", "")
        parts = data.split(":")
        platform = parts[0]
        quantity = parts[1]
        
        await state.clear()
        asyncio.create_task(show_loading(callback_query, 'buy', platform, quantity))
        
    except Exception as e:
        logger.error(f"Error in quantity button: {e}")
        await safe_edit_message(callback_query.message, "⚠️ Ошибка", quantity_keyboard(platform))
    
    await callback_query.answer()

# --- ЖЕСТКИЙ ОБРАБОТЧИК "СВОЕ КОЛИЧЕСТВО" ---
@dp.callback_query(OrderStates.choosing_quantity, F.data.startswith("custom_qty_"))
async def handle_custom_quantity(callback_query: CallbackQuery, state: FSMContext):
    try:
        platform = callback_query.data.replace("custom_qty_", "")
        
        await state.update_data(platform=platform)
        await state.set_state(OrderStates.waiting_custom_quantity)
        
        text = f"✅ ВЫБРАНО: <b>{platform.upper()}</b>\n\n✏️ <b>ВВЕДИ СВОЕ КОЛИЧЕСТВО</b>\n\nДоступно: от 100 до 1,000,000\n\n💡 Просто напиши число в чат:"
        
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_platforms")]
        ])
        
        await safe_edit_message(callback_query.message, text, markup)
        
    except Exception as e:
        logger.error(f"Error in custom quantity: {e}")
        await safe_edit_message(callback_query.message, "⚠️ Ошибка", quantity_keyboard(platform))
    
    await callback_query.answer()

# --- ЖЕСТКИЙ ОБРАБОТЧИК НАЗАД К ПЛАТФОРМАМ ---
@dp.callback_query(F.data == "back_to_platforms")
async def back_to_platforms(callback_query: CallbackQuery, state: FSMContext):
    try:
        await state.set_state(OrderStates.choosing_platform)
        
        text = "📌 <b>ВЫБЕРИ ПЛАТФОРМУ:</b>"
        
        if os.path.exists("kol.jpg"):
            photo = FSInputFile("kol.jpg")
            await callback_query.message.delete()
            await safe_send_message(callback_query.message.chat.id, photo=photo, caption=text, reply_markup=platforms_keyboard())
        else:
            await safe_edit_message(callback_query.message, text, platforms_keyboard())
            
    except Exception as e:
        logger.error(f"Error in back_to_platforms: {e}")
        await safe_edit_message(callback_query.message, "⚠️ Ошибка", main_menu())
    
    await callback_query.answer()

# --- ЖЕСТКИЙ ОБРАБОТЧИК РУЧНОГО ВВОДА КОЛИЧЕСТВА ---
@dp.message(OrderStates.waiting_custom_quantity)
async def handle_custom_quantity_input(message: types.Message, state: FSMContext):
    try:
        user_data = await state.get_data()
        platform = user_data.get('platform')
        quantity_text = message.text.strip()
        
        try:
            quantity = int(quantity_text)
            if quantity < 100:
                error_msg = await message.reply("❌ Минимальное количество - 100 подписчиков!\n\nПопробуй еще раз:")
                await asyncio.sleep(3)
                await safe_delete_message(error_msg)
                await safe_delete_message(message)
                return
            if quantity > 1000000:
                error_msg = await message.reply("❌ Максимальное количество - 1,000,000 подписчиков!\n\nПопробуй еще раз:")
                await asyncio.sleep(3)
                await safe_delete_message(error_msg)
                await safe_delete_message(message)
                return
        except ValueError:
            error_msg = await message.reply("❌ Пожалуйста, введи число!\n\nПример: 1000")
            await asyncio.sleep(3)
            await safe_delete_message(error_msg)
            await safe_delete_message(message)
            return
        
        await safe_delete_message(message)
        
        class FakeMessage:
            def __init__(self, msg):
                self.chat = msg.chat
                self.message_id = None
        
        class FakeCallback:
            def __init__(self, msg):
                self.message = FakeMessage(msg)
                self.from_user = msg.from_user
        
        fake_callback = FakeCallback(message)
        await state.clear()
        asyncio.create_task(show_loading(fake_callback, 'buy', platform, quantity))
        
    except Exception as e:
        logger.error(f"Error in custom quantity input: {e}")
        await state.clear()
        await safe_send_message(message.chat.id, "⚠️ Ошибка. Попробуйте снова /start")

# --- ЖЕСТКИЙ ОБРАБОТЧИК НАЗАД В ГЛАВНОЕ МЕНЮ ---
@dp.callback_query(F.data == "back_to_start")
async def back_to_start(callback_query: CallbackQuery, state: FSMContext):
    try:
        await state.clear()
        username = callback_query.from_user.first_name
        
        welcome_text = (
            f"🔥<b>добро пожаловать в {BOT_NAME}</b>🔥\n\n"
            f"————————————————\n"
            f"|— 🚀быстрая накрутка\n"
            f"|— 🌐быстрый менеджер\n"
            f"|— 🔥быстрый старт\n"
            f"|— 🛍️дешёвые цены\n"
            f"————————————————\n"
            f"👇<b>выбери свое</b>👇"
        )
        
        if os.path.exists("Start.jpg"):
            photo = FSInputFile("Start.jpg")
            await callback_query.message.delete()
            await safe_send_message(callback_query.message.chat.id, photo=photo, caption=welcome_text, reply_markup=main_menu())
        else:
            await safe_edit_message(callback_query.message, welcome_text, main_menu())
            
    except Exception as e:
        logger.error(f"Error in back_to_start: {e}")
        await safe_edit_message(callback_query.message, "⚠️ Ошибка", main_menu())
    
    await callback_query.answer()

# --- ЖЕСТКИЙ ОБРАБОТЧИК ДЛЯ ВСЕХ ОСТАЛЬНЫХ СООБЩЕНИЙ ---
@dp.message()
async def handle_other_messages(message: types.Message, state: FSMContext):
    current_state = await state.get_state()
    if not current_state:
        await send_welcome(message, state)

# --- ЖЕСТКИЙ ГЛОБАЛЬНЫЙ ОБРАБОТЧИК ОШИБОК ---
@dp.errors()
async def global_error_handler(update: types.Update, exception: Exception):
    logger.error(f"GLOBAL ERROR: {exception}")
    try:
        if update.callback_query:
            await update.callback_query.answer("⚠️ Ошибка, попробуйте еще раз", show_alert=True)
        elif update.message:
            await update.message.answer("⚠️ Произошла ошибка. Напишите /start")
    except:
        pass
    return True

# --- ЖЕСТКИЙ ЗАПУСК БОТА ---
async def main():
    logger.info(f"🔥 {BOT_NAME} ЗАПУЩЕН! 🔥")
    logger.info(f"📢 Канал: {CHANNEL_LINK}")
    logger.info(f"💸 Менеджер: @{MANAGER_USERNAME}")
    logger.info("⚡ ЖЕСТКИЙ РЕЖИМ АКТИВИРОВАН ⚡")
    logger.info("📸 Картинки: Start.jpg, kol.jpg, garant.jpg")
    
    while True:
        try:
            await dp.start_polling(bot)
        except Exception as e:
            logger.error(f"Polling error: {e}")
            await asyncio.sleep(5)

if __name__ == "__main__":
    asyncio.run(main())
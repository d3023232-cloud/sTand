import os
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.dispatcher import FSMContext  # <-- ВАЖНО: Исправлен импорт
from dotenv import load_dotenv
import asyncio

# Загрузка переменных окружения
load_dotenv()
BOT_TOKEN = os.getenv('BOT_TOKEN')
ADMIN_ID = int(os.getenv('ADMIN_ID'))

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)

# --- Глобальные настройки (в реальном проекте хранить в БД) ---
GLOBAL_SETTINGS = {
    'rate': 0.85,          # Курс за 1 голду
    'min_payout': 500       # Минимальная сумма вывода
}

# --- Машина состояний для пользователей ---
class UserStates(StatesGroup):
    waiting_for_avatar = State()
    waiting_for_requisites = State()
    waiting_for_gold_amount = State()
    waiting_for_new_avatar = State()
    waiting_for_new_requisites = State()

# --- Машина состояний для админа ---
class AdminStates(StatesGroup):
    waiting_for_rate = State()
    waiting_for_min_payout = State()
    entering_price = State()
    entering_skin_name = State()
    entering_pattern = State()
    waiting_for_screenshot = State()
    rejecting_payment = State()

# --- База данных в памяти (для примера) ---
users_db = {} 
applications_db = [] 

# --- Вспомогательные функции ---
def get_user_menu(user_id):
    user = users_db.get(user_id, {})
    stats = user.get('stats', {'sold': 0, 'earned': 0})
    reqs = user.get('requisites', 'Не указаны')
    
    text = (
        "🏠 ГЛАВНОЕ МЕНЮ\n\n"
        "📊 Ваша статистика:\n"
        f"Продано голды: {stats['sold']}\n"
        f"Заработано: {stats['earned']} руб.\n\n"
        f"💱 Текущий курс: {GLOBAL_SETTINGS['rate']} руб/голда\n"
        f"💳 Активные реквизиты: {reqs}\n"
    )
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    btn_sell = types.InlineKeyboardButton("🟢 ПРОДАТЬ ГОЛДУ", callback_data="sell_gold")
    btn_settings = types.InlineKeyboardButton("🔵 НАСТРОЙКИ", callback_data="settings")
    btn_payout = types.InlineKeyboardButton("💸 ВЫПЛАТЫ", callback_data="payout_info")
    
    markup.add(btn_sell, btn_settings, btn_payout)
    return text, markup

# --- Хендлеры Пользователя ---

@dp.message_handler(commands=['start'])
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    if user_id not in users_db:
        users_db[user_id] = {'stats': {'sold': 0, 'earned': 0}}
        await message.answer("🎮 Добро пожаловать в бот по скупке голды Standoff 2!\n\nДля начала работы отправьте скриншот вашей аватарки из игры.")
        await UserStates.waiting_for_avatar.set()
    else:
        text, markup = get_user_menu(user_id)
        await message.answer(text, reply_markup=markup)

@dp.message_handler(state=UserStates.waiting_for_avatar, content_types=['photo', 'text'])
async def process_avatar(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    users_db[user_id]['avatar'] = "avatar_received" 
    await message.answer("✅ Аватарка получена!\n\nТеперь укажите номер телефона или карты для получения выплат.\nТакже напишите, какой это банк (например: Сбербанк, Тинькофф).")
    await UserStates.waiting_for_requisites.set()

@dp.message_handler(state=UserStates.waiting_for_requisites)
async def process_requisites(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    users_db[user_id]['requisites'] = message.text
    await state.finish()
    text, markup = get_user_menu(user_id)
    await message.answer(text, reply_markup=markup)

@dp.callback_query_handler(lambda c: c.data == 'settings')
async def cb_settings(call: types.CallbackQuery):
    markup = types.InlineKeyboardMarkup(row_width=1)
    btn_avatar = types.InlineKeyboardButton("Изменить аватарку", callback_data="set_new_avatar")
    btn_reqs = types.InlineKeyboardButton("Изменить реквизиты", callback_data="set_new_reqs")
    btn_back = types.InlineKeyboardButton("Назад", callback_data="back_to_menu")
    markup.add(btn_avatar, btn_reqs, btn_back)
    await call.message.edit_text("🔵 Настройки профиля:\nВыберите, что хотите изменить:", reply_markup=markup)

@dp.callback_query_handler(lambda c: c.data == 'set_new_avatar')
async def cb_set_avatar(call: types.CallbackQuery):
    await call.message.answer("Отправьте новую аватарку:")
    await UserStates.waiting_for_new_avatar.set()

@dp.message_handler(state=UserStates.waiting_for_new_avatar, content_types=['photo', 'text'])
async def process_new_avatar(message: types.Message, state: FSMContext):
    users_db[message.from_user.id]['avatar'] = "updated"
    await state.finish()
    await message.answer("✅ Аватарка обновлена!")
    text, markup = get_user_menu(message.from_user.id)
    await message.answer(text, reply_markup=markup)

@dp.callback_query_handler(lambda c: c.data == 'set_new_reqs')
async def cb_set_reqs(call: types.CallbackQuery):
    await call.message.answer("Отправьте новые реквизиты (Номер + Банк):")
    await UserStates.waiting_for_new_requisites.set()

@dp.message_handler(state=UserStates.waiting_for_new_requisites)
async def process_new_reqs(message: types.Message, state: FSMContext):
    users_db[message.from_user.id]['requisites'] = message.text
    await state.finish()
    await message.answer("✅ Реквизиты обновлены!")
    text, markup = get_user_menu(message.from_user.id)
    await message.answer(text, reply_markup=markup)

@dp.callback_query_handler(lambda c: c.data == 'back_to_menu')
async def cb_back_menu(call: types.CallbackQuery):
    text, markup = get_user_menu(call.from_user.id)
    await call.message.edit_text(text, reply_markup=markup)

@dp.callback_query_handler(lambda c: c.data == 'sell_gold')
async def cb_sell_gold(call: types.CallbackQuery):
    await call.message.answer(
        f"Напишите, сколько голды вы хотите продать\n\nКурс: {GLOBAL_SETTINGS['rate']} руб. за 1 голду\n\n⚠️ Минимальная продажа от 100 голды и выше!"
    )
    await UserStates.waiting_for_gold_amount.set()

@dp.message_handler(state=UserStates.waiting_for_gold_amount)
async def process_gold_amount(message: types.Message, state: FSMContext):
    try:
        amount = float(message.text.replace(',', '.'))
        if amount < 100:
            await message.answer("❌ Минимальная продажа от 100 голды!")
            return
        
        total_rub = round(amount * GLOBAL_SETTINGS['rate'], 2)
        
        markup = types.InlineKeyboardMarkup(row_width=2)
        btn_confirm = types.InlineKeyboardButton("✅ Оформить заявку", callback_data="confirm_sell")
        btn_cancel = types.InlineKeyboardButton("❌ Отказ", callback_data="cancel_sell")
        markup.add(btn_confirm, btn_cancel)
        
        async with state.proxy() as data:
            data['gold_amount'] = amount
            data['total_rub'] = total_rub
            
        await message.answer(
            f"💰 Расчет стоимости:\n\nКоличество голды: {amount}\nКурс: {GLOBAL_SETTINGS['rate']} руб./голда\nИтого к выплате: {total_rub} руб.",
            reply_markup=markup
        )
    except ValueError:
        await message.answer("Пожалуйста, введите число.")

@dp.callback_query_handler(lambda c: c.data == 'cancel_sell', state=UserStates.waiting_for_gold_amount)
async def cb_cancel_sell(call: types.CallbackQuery, state: FSMContext):
    await state.finish()
    text, markup = get_user_menu(call.from_user.id)
    await call.message.edit_text(text, reply_markup=markup)

@dp.callback_query_handler(lambda c: c.data == 'confirm_sell', state=UserStates.waiting_for_gold_amount)
async def cb_confirm_sell(call: types.CallbackQuery, state: FSMContext):
    async with state.proxy() as data:
        app_data = {
            'user_id': call.from_user.id,
            'gold': data['gold_amount'],
            'rub': data['total_rub'],
            'status': 'new',
            'admin_price': None,
            'skin_name': None,
            'pattern': None,
            'screenshot_id': None
        }
        applications_db.append(app_data)
        await state.finish()
        
    await call.message.answer("✅ Заявка отправлена. Ожидайте уведомления от бота.")
    
    admin_text = (
        f"🆕 Новая заявка!\n"
        f"User ID: {call.from_user.id}\n"
        f"Голды: {app_data['gold']}\n"
        f"Примерная сумма: {app_data['rub']} руб."
    )
    admin_markup = types.InlineKeyboardMarkup(row_width=1)
    # Формируем callback_data для кнопки админа
    current_idx = len(applications_db) - 1
    admin_markup.add(types.InlineKeyboardButton("Оформить заявку", callback_data=f"admin_process_{current_idx}"))
    
    await bot.send_message(ADMIN_ID, admin_text, reply_markup=admin_markup)

@dp.callback_query_handler(lambda c: c.data == 'payout_info')
async def cb_payout_info(call: types.CallbackQuery):
    await call.message.answer(
        f"💸 Информация о выплатах:\n\nМинимальная сумма для вывода: {GLOBAL_SETTINGS['min_payout']} руб.\n(Лимит устанавливается администрацией)\n\nВыплаты происходят от организации в виде заработной платы."
    )

# --- Хендлеры Администратора ---

@dp.message_handler(commands=['admin'])
async def cmd_admin(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("📋 Заявки", callback_data="admin_apps"),
        types.InlineKeyboardButton("📊 Статистика", callback_data="admin_stats"),
        types.InlineKeyboardButton("⚙️ Настройки курса", callback_data="admin_settings")
    )
    await message.answer("👑 Панель Администратора", reply_markup=markup)

@dp.callback_query_handler(lambda c: c.data == "admin_settings")
async def cb_admin_settings(call: types.CallbackQuery):
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(f"✏️ Изменить курс ({GLOBAL_SETTINGS['rate']})", callback_data="set_rate"),
        types.InlineKeyboardButton(f"✏️ Изменить мин. вывод ({GLOBAL_SETTINGS['min_payout']})", callback_data="set_min_payout")
    )
    await call.message.edit_text("⚙️ Управление курсом и лимитами", reply_markup=markup)

@dp.callback_query_handler(lambda c: c.data == "set_rate")
async def cb_set_rate(call: types.CallbackQuery):
    await call.message.answer("Введите новый курс за 1 голду:")
    await AdminStates.waiting_for_rate.set()

@dp.message_handler(state=AdminStates.waiting_for_rate)
async def process_new_rate(message: types.Message, state: FSMContext):
    try:
        GLOBAL_SETTINGS['rate'] = float(message.text.replace(',', '.'))
        await message.answer(f"✅ Курс обновлен: {GLOBAL_SETTINGS['rate']} руб.")
        await state.finish()
    except:
        await message.answer("Ошибка ввода.")

@dp.callback_query_handler(lambda c: c.data == "set_min_payout")
async def cb_set_min_payout(call: types.CallbackQuery):
    await call.message.answer("Введите минимальную сумму для выплаты (руб):")
    await AdminStates.waiting_for_min_payout.set()

@dp.message_handler(state=AdminStates.waiting_for_min_payout)
async def process_new_min_payout(message: types.Message, state: FSMContext):
    try:
        GLOBAL_SETTINGS['min_payout'] = int(message.text)
        await message.answer(f"✅ Минимальный вывод обновлен: {GLOBAL_SETTINGS['min_payout']} руб.")
        await state.finish()
    except:
        await message.answer("Ошибка ввода.")

# --- ИСПРАВЛЕННАЯ ЛОГИКА КНОПКИ "ОФОРМИТЬ ЗАЯВКУ" ---

@dp.callback_query_handler(lambda c: c.data.startswith("admin_process_"))
async def cb_admin_process_app(call: types.CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        await call.answer("Нет прав!", show_alert=True)
        return

    try:
        idx = int(call.data.split("_")[-1])
        if idx >= len(applications_db):
            await call.answer("Заявка не найдена.", show_alert=True)
            return
            
        # Сохраняем индекс заявки в состояние админа
        async with dp.current_state(chat=call.from_user.id, user=call.from_user.id).proxy() as data:
            data['app_idx'] = idx
        
        await call.message.answer(f"Оформляем заявку #{idx}. Введите точную цену с копейками:")
        # ПЕРЕХОД В СОСТОЯНИЕ ВВОДА ЦЕНЫ
        await AdminStates.entering_price.set()
        
    except (ValueError, IndexError):
        await call.answer("Ошибка данных.", show_alert=True)

@dp.message_handler(state=AdminStates.entering_price)
async def process_admin_price(message: types.Message, state: FSMContext):
    async with state.proxy() as data:
        data['price'] = message.text
    
    # ПЕРЕХОД К СЛЕДУЮЩЕМУ ШАГУ (используем .set())
    await AdminStates.entering_skin_name.set()
    await message.answer("Введите название скина:")

@dp.message_handler(state=AdminStates.entering_skin_name)
async def process_admin_skin(message: types.Message, state: FSMContext):
    async with state.proxy() as data:
        data['skin'] = message.text
        
    # ПЕРЕХОД К ПАТТЕРНУ
    await AdminStates.entering_pattern.set()
    await message.answer("Введите паттерн:")

@dp.message_handler(state=AdminStates.entering_pattern)
async def process_admin_pattern(message: types.Message, state: FSMContext):
    async with state.proxy() as data:
        data['pattern'] = message.text
        
    # ПЕРЕХОД К ФОТО
    await AdminStates.waiting_for_screenshot.set()
    await message.answer("Отправьте скриншот скина сверху:")

@dp.message_handler(state=AdminStates.waiting_for_screenshot, content_types=['photo'])
async def process_admin_screenshot(message: types.Message, state: FSMContext):
    async with state.proxy() as data:
        idx = data['app_idx']
        price = data['price']
        skin = data['skin']
        pattern = data['pattern']
        photo_id = message.photo[-1].file_id
        
    app = applications_db[idx]
    app['status'] = 'admin_processing'
    app['admin_price'] = price
    app['skin_name'] = skin
    app['pattern'] = pattern
    app['screenshot_id'] = photo_id
    
    user_id = app['user_id']
    user_text = (
        f"[СКРИНШОТ СКИНА]\n\n"
        f"Скин выставлен на рынок! \n"
        f"Скин: {skin} ({pattern})\n"
        f"Цена: {price} руб.\n\n"
        f"Купите в течение 24 часов, иначе сделка сорвется."
    )
    
    await bot.send_photo(user_id, photo_id, caption=user_text)
    await message.answer("✅ Заявка оформлена и отправлена пользователю.")
    
    # Запуск таймера на 10 минут
    asyncio.create_task(send_check_button(user_id, idx))
    
    await state.finish()

async def send_check_button(user_id, app_idx):
    await asyncio.sleep(600) # 10 минут
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("Проверить мою оплату", callback_data=f"check_payment_{app_idx}"))
    try:
        await bot.send_message(user_id, "Прошло 10 минут. Если оплата поступила, нажмите кнопку ниже:", reply_markup=markup)
    except:
        pass

@dp.callback_query_handler(lambda c: c.data.startswith("check_payment_"))
async def cb_check_payment(call: types.CallbackQuery):
    idx = int(call.data.split("_")[-1])
    app = applications_db[idx]
    app['status'] = 'user_check'
    
    await call.message.edit_text("✅ Проверка отправлена администратору. Ожидайте.")
    
    admin_markup = types.InlineKeyboardMarkup(row_width=1)
    admin_markup.add(
        types.InlineKeyboardButton("✅ Выдать сумму", callback_data=f"pay_app_{idx}"),
        types.InlineKeyboardButton("❌ Отказаться", callback_data=f"reject_app_{idx}")
    )
    await bot.send_message(ADMIN_ID, f"⚠️ Пользователь {app['user_id']} запросил проверку оплаты по заявке #{idx}", reply_markup=admin_markup)

@dp.callback_query_handler(lambda c: c.data.startswith("pay_app_"))
async def cb_pay_app(call: types.CallbackQuery):
    idx = int(call.data.split("_")[-1])
    app = applications_db[idx]
    user_id = app['user_id']
    
    if user_id in users_db:
        users_db[user_id]['stats']['sold'] += app['gold']
        users_db[user_id]['stats']['earned'] += float(app['admin_price'])
        
    app['status'] = 'paid'
    await bot.send_message(user_id, "✅ Оплата произведена! Средства зачислены в статистику.")
    await call.message.edit_text("✅ Выплата подтверждена.")

@dp.callback_query_handler(lambda c: c.data.startswith("reject_app_"))
async def cb_reject_app(call: types.CallbackQuery):
    await call.message.answer("Введите причину отказа:")
    await AdminStates.rejecting_payment.set()

if __name__ == '__main__':
    from aiogram import executor
    executor.start_polling(dp, skip_updates=True)

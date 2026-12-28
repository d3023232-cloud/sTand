import os
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.dispatcher import FSMContext
from dotenv import load_dotenv
import asyncio

# Загрузка переменных окружения
load_dotenv()
BOT_TOKEN = os.getenv('BOT_TOKEN')
ADMIN_ID = int(os.getenv('ADMIN_ID'))

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)

# --- Глобальные настройки ---
GLOBAL_SETTINGS = {
    'rate': 0.85,
    'min_payout': 500
}

# --- Состояния ---
class UserStates(StatesGroup):
    waiting_for_avatar = State()
    waiting_for_requisites = State()
    waiting_for_gold_amount = State()
    waiting_for_new_avatar = State()
    waiting_for_new_requisites = State()

class AdminStates(StatesGroup):
    waiting_for_rate = State()
    waiting_for_min_payout = State()
    entering_price = State()
    entering_skin_name = State()
    entering_pattern = State()
    waiting_for_screenshot = State()
    rejecting_payment = State()

# --- Базы данных (в памяти) ---
users_db = {} 
applications_db = [] 

# ==========================================
#        ФУНКЦИИ КРАСИВОГО ОФОРМЛЕНИЯ
# ==========================================

def get_user_menu(user_id):
    """Формирует главное меню с красивой типографикой"""
    user = users_db.get(user_id, {})
    stats = user.get('stats', {'sold': 0, 'earned': 0})
    reqs = user.get('requisites', '<i>Не указаны</i>')
    
    text = (
        "<b>🏠 ГЛАВНОЕ МЕНЮ</b>\n\n"
        "<b>📊 Ваша статистика:</b>\n"
        f"Продано голды: <code>{stats['sold']}</code>\n"
        f"Заработано: <code>{stats['earned']}</code> руб.\n\n"
        f"<b>💱 Текущий курс:</b> <code>{GLOBAL_SETTINGS['rate']}</code> руб/голда\n"
        f"<b>💳 Реквизиты:</b> {reqs}\n"
    )
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("🟢 ПРОДАТЬ ГОЛДУ", callback_data="sell_gold"),
        types.InlineKeyboardButton("🔵 НАСТРОЙКИ", callback_data="settings"),
        types.InlineKeyboardButton("💸 ВЫПЛАТЫ", callback_data="payout_info")
    )
    return text, markup

# ==========================================
#           ХЕНДЛЕРЫ ПОЛЬЗОВАТЕЛЯ
# ==========================================

@dp.message_handler(commands=['start'])
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    if user_id not in users_db:
        users_db[user_id] = {'stats': {'sold': 0, 'earned': 0}}
        await message.answer(
            "<b>🎮 Добро пожаловать в Standoff Gold!</b>\n\n"
            "<i>Для начала работы отправьте скриншот вашей аватарки из игры.</i>",
            parse_mode="HTML"
        )
        await UserStates.waiting_for_avatar.set()
    else:
        text, markup = get_user_menu(user_id)
        await message.answer(text, reply_markup=markup, parse_mode="HTML")

@dp.message_handler(state=UserStates.waiting_for_avatar, content_types=['photo', 'text'])
async def process_avatar(message: types.Message, state: FSMContext):
    users_db[message.from_user.id]['avatar'] = "received"
    await message.answer(
        "<b>✅ Аватарка получена!</b>\n\n"
        "<i>Теперь укажите реквизиты для выплат.</i>\n"
        "Напишите номер телефона или карты, а также название банка.",
        parse_mode="HTML"
    )
    await UserStates.waiting_for_requisites.set()

@dp.message_handler(state=UserStates.waiting_for_requisites)
async def process_requisites(message: types.Message, state: FSMContext):
    users_db[message.from_user.id]['requisites'] = message.text
    await state.finish()
    text, markup = get_user_menu(message.from_user.id)
    await message.answer(text, reply_markup=markup, parse_mode="HTML")

@dp.callback_query_handler(lambda c: c.data == 'settings')
async def cb_settings(call: types.CallbackQuery):
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("Изменить аватарку", callback_data="set_new_avatar"),
        types.InlineKeyboardButton("Изменить реквизиты", callback_data="set_new_reqs"),
        types.InlineKeyboardButton("Назад", callback_data="back_to_menu")
    )
    await call.message.edit_text("<b>🔵 Настройки профиля</b>\n<i>Выберите действие:</i>", reply_markup=markup, parse_mode="HTML")

@dp.callback_query_handler(lambda c: c.data in ['set_new_avatar', 'set_new_reqs'])
async def cb_change_setting(call: types.CallbackQuery):
    if call.data == 'set_new_avatar':
        await call.message.answer("<i>Отправьте новую аватарку:</i>", parse_mode="HTML")
        await UserStates.waiting_for_new_avatar.set()
    else:
        await call.message.answer("<i>Отправьте новые реквизиты (Номер + Банк):</i>", parse_mode="HTML")
        await UserStates.waiting_for_new_requisites.set()

@dp.message_handler(state=[UserStates.waiting_for_new_avatar, UserStates.waiting_for_new_requisites], content_types=['photo', 'text'])
async def process_update_profile(message: types.Message, state: FSMContext):
    current_state = await dp.current_state(chat=message.from_user.id, user=message.from_user.id).get_state()
    
    if current_state == UserStates.waiting_for_new_avatar.state:
        users_db[message.from_user.id]['avatar'] = "updated"
        msg = "<b>✅ Аватарка успешно обновлена!</b>"
    else:
        users_db[message.from_user.id]['requisites'] = message.text
        msg = "<b>✅ Реквизиты успешно обновлены!</b>"
        
    await state.finish()
    await message.answer(msg, parse_mode="HTML")
    text, markup = get_user_menu(message.from_user.id)
    await message.answer(text, reply_markup=markup, parse_mode="HTML")

@dp.callback_query_handler(lambda c: c.data == 'back_to_menu')
async def cb_back_menu(call: types.CallbackQuery):
    text, markup = get_user_menu(call.from_user.id)
    await call.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

@dp.callback_query_handler(lambda c: c.data == 'sell_gold')
async def cb_sell_gold(call: types.CallbackQuery):
    await call.message.answer(
        "<b>💰 Продажа голды</b>\n\n"
        f"Текущий курс: <code>{GLOBAL_SETTINGS['rate']}</code> руб.\n"
        "<i>Введите количество голды для продажи:</i>\n\n"
        "<b>⚠️ Минимальная сумма: 100 голды</b>",
        parse_mode="HTML"
    )
    await UserStates.waiting_for_gold_amount.set()

@dp.message_handler(state=UserStates.waiting_for_gold_amount)
async def process_gold_amount(message: types.Message, state: FSMContext):
    try:
        amount = float(message.text.replace(',', '.'))
        if amount < 100:
            await message.answer("<b>❌ Ошибка:</b> <i>Минимум 100 голды!</i>", parse_mode="HTML")
            return
        
        total_rub = round(amount * GLOBAL_SETTINGS['rate'], 2)
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("✅ Оформить", callback_data="confirm_sell"),
            types.InlineKeyboardButton("❌ Отказ", callback_data="cancel_sell")
        )
        
        async with state.proxy() as data:
            data['gold_amount'] = amount
            data['total_rub'] = total_rub
            
        await message.answer(
            f"<b>💰 Расчет стоимости:</b>\n\n"
            f"Количество: <code>{amount}</code> голды\n"
            f"Курс: <code>{GLOBAL_SETTINGS['rate']}</code> руб.\n"
            f"<b>Итого к выплате: <code>{total_rub}</code> руб.</b>",
            reply_markup=markup, parse_mode="HTML"
        )
    except ValueError:
        await message.answer("<i>Пожалуйста, введите корректное число.</i>", parse_mode="HTML")

@dp.callback_query_handler(lambda c: c.data == 'cancel_sell', state=UserStates.waiting_for_gold_amount)
async def cb_cancel_sell(call: types.CallbackQuery, state: FSMContext):
    await state.finish()
    text, markup = get_user_menu(call.from_user.id)
    await call.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

@dp.callback_query_handler(lambda c: c.data == 'confirm_sell', state=UserStates.waiting_for_gold_amount)
async def cb_confirm_sell(call: types.CallbackQuery, state: FSMContext):
    async with state.proxy() as data:
        app_data = {
            'user_id': call.from_user.id,
            'gold': data['gold_amount'],
            'rub': data['total_rub'],
            'status': 'new',
            'admin_price': None, 'skin_name': None, 'pattern': None, 'screenshot_id': None,
            'wait_msg_id': None  # ID сообщения с таймером ожидания
        }
        applications_db.append(app_data)
        await state.finish()
        
    # Отправляем пользователю сообщение с таймером ожидания
    wait_markup = types.InlineKeyboardMarkup(row_width=1)
    wait_markup.add(types.InlineKeyboardButton("⏳ Проверить мою оплату", callback_data=f"check_payment_{len(applications_db)-1}", disabled=True))
    
    wait_text = (
        "<b>✅ Заявка создана!</b>\n\n"
        "<i>Ожидайте оформления администратором...</i>\n\n"
        "⏳ <b>Статус:</b> <i>Админ готовит ваш скин</i>\n"
        "<i>Как только заявка будет оформлена, здесь появится фото и активная кнопка проверки.</i>"
    )
    
    sent_msg = await call.message.answer(wait_text, reply_markup=wait_markup, parse_mode="HTML")
    # Сохраняем ID сообщения, чтобы потом его обновить
    applications_db[-1]['wait_msg_id'] = sent_msg.message_id
    
    # Уведомление админу
    idx = len(applications_db) - 1
    admin_text = (
        f"<b>🆕 Новая заявка #{idx}</b>\n\n"
        f"User ID: <code>{call.from_user.id}</code>\n"
        f"Голды: <code>{app_data['gold']}</code>\n"
        f"Примерная сумма: <code>{app_data['rub']}</code> руб."
    )
    admin_markup = types.InlineKeyboardMarkup(row_width=1)
    admin_markup.add(types.InlineKeyboardButton("🛠 Оформить заявку", callback_data=f"admin_process_{idx}"))
    await bot.send_message(ADMIN_ID, admin_text, reply_markup=admin_markup, parse_mode="HTML")

@dp.callback_query_handler(lambda c: c.data == 'payout_info')
async def cb_payout_info(call: types.CallbackQuery):
    user_id = call.from_user.id
    user = users_db.get(user_id, {})
    earned = user.get('stats', {}).get('earned', 0)
    
    if earned < GLOBAL_SETTINGS['min_payout']:
        await call.message.answer(
            "<b>😅 У тебя пока нечего выводить!</b>\n\n"
            f"Твой текущий баланс: <code>{earned}</code> руб.\n"
            f"Минимум для вывода: <code>{GLOBAL_SETTINGS['min_payout']}</code> руб.\n\n"
            "<i>Продай голдишку и возвращайся к выводу! 💰</i>",
            parse_mode="HTML"
        )
    else:
        await call.message.answer(
            "<b>💸 Доступно к выводу:</b>\n\n"
            f"Твой баланс: <code>{earned}</code> руб.\n"
            f"Минимальная сумма: <code>{GLOBAL_SETTINGS['min_payout']}</code> руб.\n\n"
            "<u>Выплаты происходят от организации</u>\n"
            "<i>в виде официальной заработной платы.</i>\n\n"
            "<i>Функция автоматического вывода скоро будет доступна!</i>",
            parse_mode="HTML"
        )

# ==========================================
#           ХЕНДЛЕРЫ АДМИНИСТРАТОРА
# ==========================================

@dp.message_handler(commands=['admin'])
async def cmd_admin(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("📋 Заявки", callback_data="admin_apps"),
        types.InlineKeyboardButton("📊 Статистика", callback_data="admin_stats"),
        types.InlineKeyboardButton("⚙️ Настройки", callback_data="admin_settings")
    )
    await message.answer("<b>👑 Панель Администратора</b>", reply_markup=markup, parse_mode="HTML")

@dp.callback_query_handler(lambda c: c.data == "admin_apps")
async def cb_admin_apps(call: types.CallbackQuery):
    active_apps = [a for a in applications_db if a['status'] in ['new', 'admin_processing']]
    if not active_apps:
        await call.answer("Нет активных заявок.", show_alert=True)
        return
    
    text = "<b>📋 Активные заявки:</b>\n\n"
    markup = types.InlineKeyboardMarkup(row_width=1)
    
    for i, app in enumerate(active_apps):
        original_idx = applications_db.index(app)
        text += (
            f"<b>#{original_idx}</b> | <code>{app['gold']}</code> голды\n"
            f"<i>Статус:</i> {app['status']}\n\n"
        )
        markup.add(types.InlineKeyboardButton(f"Работа с #{original_idx}", callback_data=f"admin_process_{original_idx}"))
            
    await call.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

@dp.callback_query_handler(lambda c: c.data == "admin_stats")
async def cb_admin_stats(call: types.CallbackQuery):
    total_sold = sum(u['stats']['sold'] for u in users_db.values())
    total_earned = sum(u['stats']['earned'] for u in users_db.values())
    active_count = len([a for a in applications_db if a['status'] in ['new', 'admin_processing']])
    
    text = (
        "<b>📊 Статистика магазина</b>\n\n"
        f"Всего куплено голды: <code>{total_sold}</code>\n"
        f"Всего выплачено: <code>{total_earned}</code> руб.\n"
        f"Активных заявок: <code>{active_count}</code>\n"
        f"Пользователей в базе: <code>{len(users_db)}</code>"
    )
    await call.message.edit_text(text, parse_mode="HTML")

@dp.callback_query_handler(lambda c: c.data.startswith("admin_process_"))
async def cb_admin_process_app(call: types.CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    try:
        idx = int(call.data.split("_")[-1])
        if idx >= len(applications_db):
            await call.answer("Заявка не найдена.", show_alert=True)
            return
            
        async with dp.current_state(chat=call.from_user.id, user=call.from_user.id).proxy() as data:
            data['app_idx'] = idx
        
        await call.message.answer(
            f"<b>🛠 Оформление заявки #{idx}</b>\n\n"
            "<i>Шаг 1:</i> Введите точную цену выкупа с копейками:",
            parse_mode="HTML"
        )
        await AdminStates.entering_price.set()
    except:
        await call.answer("Ошибка данных.", show_alert=True)

@dp.message_handler(state=AdminStates.entering_price)
async def process_admin_price(message: types.Message, state: FSMContext):
    async with state.proxy() as data: data['price'] = message.text
    await AdminStates.entering_skin_name.set()
    await message.answer("<i>Шаг 2:</i> Введите название скина:", parse_mode="HTML")

@dp.message_handler(state=AdminStates.entering_skin_name)
async def process_admin_skin(message: types.Message, state: FSMContext):
    async with state.proxy() as data: data['skin'] = message.text
    await AdminStates.entering_pattern.set()
    await message.answer("<i>Шаг 3:</i> Введите паттерн скина:", parse_mode="HTML")

@dp.message_handler(state=AdminStates.entering_pattern)
async def process_admin_pattern(message: types.Message, state: FSMContext):
    async with state.proxy() as data: data['pattern'] = message.text
    await AdminStates.waiting_for_screenshot.set()
    await message.answer("<i>Шаг 4:</i> Отправьте скриншот скина:", parse_mode="HTML")

@dp.message_handler(state=AdminStates.waiting_for_screenshot, content_types=['photo'])
async def process_admin_screenshot(message: types.Message, state: FSMContext):
    async with state.proxy() as data:
        idx = data['app_idx']
        price, skin, pattern = data['price'], data['skin'], data['pattern']
        photo_id = message.photo[-1].file_id
        
    app = applications_db[idx]
    app.update({
        'status': 'admin_processing', 
        'admin_price': price, 
        'skin_name': skin, 
        'pattern': pattern, 
        'screenshot_id': photo_id
    })
    
    # Обновляем сообщение пользователя: убираем таймер, добавляем фото и активную кнопку
    user_text = (
        f"<b>📸 Скин выставлен на рынок!</b>\n\n"
        f"<code>{skin}</code> (<code>{pattern}</code>)\n"
        f"<b>Цена выкупа: <code>{price}</code> руб.</b>\n\n"
        "<u>⚠️ Внимание!</u>\n"
        "<i>Купите скин в течение 24 часов, иначе сделка будет автоматически отменена.</i>\n\n"
        "<i>После покупки нажмите кнопку ниже для проверки оплаты.</i>"
    )
    
    check_markup = types.InlineKeyboardMarkup(row_width=1)
    check_markup.add(types.InlineKeyboardButton("✅ Проверить мою оплату", callback_data=f"check_payment_{idx}"))
    
    try:
        # Редактируем старое сообщение с таймером
        if app.get('wait_msg_id'):
            await bot.edit_message_caption(
                chat_id=app['user_id'],
                message_id=app['wait_msg_id'],
                caption=user_text,
                reply_markup=check_markup,
                parse_mode="HTML"
            )
            # Отправляем фото отдельно, так как edit_message_caption не работает без исходного фото
            await bot.send_photo(app['user_id'], photo_id, caption=user_text, reply_markup=check_markup, parse_mode="HTML")
        else:
            await bot.send_photo(app['user_id'], photo_id, caption=user_text, reply_markup=check_markup, parse_mode="HTML")
    except Exception as e:
        logging.error(f"Ошибка обновления сообщения пользователя: {e}")
        await bot.send_photo(app['user_id'], photo_id, caption=user_text, reply_markup=check_markup, parse_mode="HTML")
        
    await message.answer("<b>✅ Заявка оформлена и отправлена игроку!</b>", parse_mode="HTML")
    await state.finish()

# --- ПРОВЕРКА ОПЛАТЫ ИГРОКОМ ---
@dp.callback_query_handler(lambda c: c.data.startswith("check_payment_"))
async def cb_check_payment(call: types.CallbackQuery):
    idx = int(call.data.split("_")[-1])
    
    if idx >= len(applications_db) or applications_db[idx]['status'] != 'admin_processing':
        await call.answer("Заявка еще не готова к проверке. Дождитесь оформления админом.", show_alert=True)
        return

    app = applications_db[idx]
    app['status'] = 'user_check'
    
    await call.message.edit_text("<b>✅ Запрос отправлен админу.</b>\n<i>Ожидайте подтверждения выплаты...</i>", parse_mode="HTML")
    
    admin_notify_text = (
        f"<b>⚠️ Подтверждение покупки!</b>\n\n"
        f"Игрок: <code>{app['user_id']}</code>\n"
        f"Заявка: <b>#{idx}</b>\n"
        f"Скин: <code>{app['skin_name']}</code> (<code>{app['pattern']}</code>)\n\n"
        f"<b>💰 СУММА К ВЫДАЧЕ: <code>{app['admin_price']}</code> РУБ.</b>\n\n"
        "<i>Проверьте поступление средств и выберите действие:</i>"
    )
    
    admin_markup = types.InlineKeyboardMarkup(row_width=1)
    admin_markup.add(
        types.InlineKeyboardButton("✅ Выдать сумму", callback_data=f"pay_app_{idx}"),
        types.InlineKeyboardButton("❌ Отказать в оплате", callback_data=f"reject_app_{idx}")
    )
    
    await bot.send_message(ADMIN_ID, admin_notify_text, parse_mode="HTML", reply_markup=admin_markup)

@dp.callback_query_handler(lambda c: c.data.startswith("pay_app_"))
async def cb_pay_app(call: types.CallbackQuery):
    idx = int(call.data.split("_")[-1])
    app = applications_db[idx]
    uid = app['user_id']
    
    if uid in users_db:
        users_db[uid]['stats']['sold'] += app['gold']
        users_db[uid]['stats']['earned'] += float(app['admin_price'])
        
    app['status'] = 'paid'
    await bot.send_message(uid, "<b>✅ Оплата подтверждена!</b>\n<i>Средства зачислены в вашу статистику.</i>", parse_mode="HTML")
    await call.message.edit_text("<b>✅ Выплата успешно проведена.</b>", parse_mode="HTML")

@dp.callback_query_handler(lambda c: c.data.startswith("reject_app_"))
async def cb_reject_app(call: types.CallbackQuery):
    await call.message.answer("<i>Введите причину отказа в выплате:</i>", parse_mode="HTML")
    await AdminStates.rejecting_payment.set()

# --- НАСТРОЙКИ КУРСА ---
@dp.callback_query_handler(lambda c: c.data == "admin_settings")
async def cb_admin_settings(call: types.CallbackQuery):
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(f"✏️ Курс (<code>{GLOBAL_SETTINGS['rate']}</code>)", callback_data="set_rate"),
        types.InlineKeyboardButton(f"✏️ Мин. вывод (<code>{GLOBAL_SETTINGS['min_payout']}</code>)", callback_data="set_min_payout")
    )
    await call.message.edit_text("<b>⚙️ Управление экономикой</b>", reply_markup=markup, parse_mode="HTML")

@dp.callback_query_handler(lambda c: c.data == "set_rate")
async def cb_set_rate(call: types.CallbackQuery):
    await call.message.answer("<i>Введите новый курс за 1 голду:</i>", parse_mode="HTML")
    await AdminStates.waiting_for_rate.set()

@dp.message_handler(state=AdminStates.waiting_for_rate)
async def process_new_rate(message: types.Message, state: FSMContext):
    try:
        GLOBAL_SETTINGS['rate'] = float(message.text.replace(',', '.'))
        await message.answer(f"<b>✅ Курс обновлен:</b> <code>{GLOBAL_SETTINGS['rate']}</code> руб.", parse_mode="HTML")
    except: 
        await message.answer("<b>❌ Ошибка ввода.</b> <i>Используйте точку или запятую.</i>", parse_mode="HTML")
    await state.finish()

@dp.callback_query_handler(lambda c: c.data == "set_min_payout")
async def cb_set_min_payout(call: types.CallbackQuery):
    await call.message.answer("<i>Введите минимальную сумму для выплаты (руб):</i>", parse_mode="HTML")
    await AdminStates.waiting_for_min_payout.set()

@dp.message_handler(state=AdminStates.waiting_for_min_payout)
async def process_new_min_payout(message: types.Message, state: FSMContext):
    try:
        GLOBAL_SETTINGS['min_payout'] = int(message.text)
        await message.answer(f"<b>✅ Лимит обновлен:</b> <code>{GLOBAL_SETTINGS['min_payout']}</code> руб.", parse_mode="HTML")
    except: 
        await message.answer("<b>❌ Ошибка ввода.</b>", parse_mode="HTML")
    await state.finish()

if __name__ == '__main__':
    from aiogram import executor
    executor.start_polling(dp, skip_updates=True)

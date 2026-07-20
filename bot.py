import telebot
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from telebot import types
import datetime

TOKEN = "8705300523:AAG3bKZ5KmxJUxvpMHHQxC8zMyMeRnAfUIk"
bot = telebot.TeleBot(TOKEN)

pending_requests = {}

def get_sheet(name):
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
    client = gspread.authorize(creds)
    sheet = client.open("Графік відпусток_Front_топ-склад").worksheet(name)
    return sheet

@bot.message_handler(commands=["start"])
def start(message):
    bot.reply_to(message, "Привіт! Щоб подати заявку на відпустку напиши:\nвідпустка ДД.ММ.РРРР ДД.ММ.РРРР\n\nНаприклад:\nвідпустка 01.08.2026 15.08.2026")

@bot.message_handler(func=lambda m: m.text and m.text.lower().startswith("відпустка"))
def handle_vacation_request(message):
    try:
        parts = message.text.strip().split()
        start_date = parts[1]
        end_date = parts[2]
        user_id = str(message.chat.id)

        sheet = get_sheet("managers")
        data = sheet.get_all_values()

        manager_chat_id = None
        worker_name = None
        for row in data[1:]:
            if row[5] == user_id:
                worker_name = row[0]
                manager_chat_id = row[4]
                break

        if not manager_chat_id:
            bot.reply_to(message, "Вас не знайдено в системі. Зверніться до HR.")
            return

        request_id = f"{user_id}_{datetime.datetime.now().strftime('%H%M%S')}"
        pending_requests[request_id] = {
            "worker_name": worker_name,
            "worker_chat_id": user_id,
            "start": start_date,
            "end": end_date
        }

        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("Так", callback_data=f"approve_{request_id}"),
            types.InlineKeyboardButton("Ні", callback_data=f"reject_{request_id}")
        )

        bot.send_message(
            manager_chat_id,
            f"{worker_name} просить відпустку {start_date} - {end_date}. Погодити?",
            reply_markup=markup
        )
        bot.reply_to(message, "Заявку надіслано керівнику. Очікуйте відповіді.")

    except Exception as e:
        bot.reply_to(message, "Помилка. Перевір формат: відпустка ДД.ММ.РРРР ДД.ММ.РРРР")

@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    data = call.data
    action, request_id = data.split("_", 1)
    req = pending_requests.get(request_id)

    if not req:
        bot.answer_callback_query(call.id, "Заявка не знайдена.")
        return

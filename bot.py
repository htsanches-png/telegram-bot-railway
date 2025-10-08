import os
import logging
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, JobQueue

# ================= НАСТРОЙКИ =================
BOT_TOKEN = os.getenv("TELEGRAM_TOKEN")  # <-- токен берём из переменной окружения
CHECK_INTERVAL = 600  # интервал в секундах (10 минут)
REF_LINK = "https://www.binance.com/ru/register?ref=твоя_партнёрка"

logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(message)s')
CHANNEL_ID = None  # сюда сохраняется chat_id после /getid


# ================= Функция получения Funding Rates =================
def get_binance_funding_rates():
    url = "https://fapi.binance.com/fapi/v1/premiumIndex"
    response = requests.get(url)
    data = response.json()
    results = []
    for item in data:
        if "USDT" in item["symbol"]:
            rate = float(item["lastFundingRate"]) * 100
            results.append((item["symbol"], rate))
    results.sort(key=lambda x: abs(x[1]), reverse=True)
    return results[:20]


# ================= Функция отправки сообщения в канал =================
async def send_rates(context: ContextTypes.DEFAULT_TYPE):
    global CHANNEL_ID
    if not CHANNEL_ID:
        logging.warning("❌ CHANNEL_ID не установлен. Используй /getid в канале.")
        return

    rates = get_binance_funding_rates()
    text = "📊 *Binance Funding Rates (топ 20)*\n\n"
    for symbol, rate in rates:
        sign = "🟢" if rate > 0 else "🔴"
        text += f"{sign} `{symbol}`: `{rate:.4f}%`\n"
    text += f"\n💰 Торгуй на Binance и получай бонусы: [Перейти по ссылке]({REF_LINK})"

    try:
        await context.bot.send_message(chat_id=CHANNEL_ID, text=text, parse_mode="Markdown")
        logging.info("✅ Сообщение отправлено в канал.")
    except Exception as e:
        logging.error(f"❌ Ошибка при отправке сообщения: {e}")


# ================= Команды бота =================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "✅ Бот запущен!\n"
        "Используй команду /getid в канале, чтобы получить его chat_id.\n"
        "После этого отправь /auto для автоматической публикации Funding Rates."
    )


async def getid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global CHANNEL_ID
    chat = update.effective_chat
    CHANNEL_ID = chat.id
    await update.message.reply_text(
        f"✅ Chat Title: {chat.title if hasattr(chat, 'title') else 'Личный чат'}\n"
        f"Chat ID установлен: {CHANNEL_ID}"
    )
    logging.info(f"✅ CHANNEL_ID установлен: {CHANNEL_ID}")


async def auto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    job_queue: JobQueue = context.job_queue
    global CHANNEL_ID

    if not CHANNEL_ID:
        await update.message.reply_text("❌ Сначала установи chat_id командой /getid в канале!")
        return

    existing_jobs = job_queue.get_jobs_by_name("auto_channel_job")
    if existing_jobs:
        await update.message.reply_text("🔄 Автообновление уже включено.")
        return

    job_queue.run_repeating(send_rates, interval=CHECK_INTERVAL, first=1, name="auto_channel_job")
    await update.message.reply_text("🚀 Автообновление включено! Данные будут публиковаться каждые 10 минут.")


# ================= Основной запуск бота =================
if __name__ == '__main__':
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("getid", getid))
    app.add_handler(CommandHandler("auto", auto))
    logging.info("✅ Бот запущен. Используй /start, /getid и /auto.")
    app.run_polling()
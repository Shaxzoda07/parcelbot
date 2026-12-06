import asyncio
from django.conf import settings

def send_telegram_message(chat_id, text, reply_markup=None):
    if not settings.BOT_TOKEN or not chat_id:
        return False
    from telegram import Bot
    async def _send():
        async with Bot(settings.BOT_TOKEN) as bot:
            await bot.send_message(chat_id=chat_id, text=text, reply_markup=reply_markup)
    try:
        asyncio.run(_send())
        return True
    except Exception:
        return False

def notify_customer(parcel):
    if parcel.customer_telegram_id:
        send_telegram_message(parcel.customer_telegram_id,
            f"📦 {parcel.tracking_code}\nYangi holat: {parcel.get_status_display()}")

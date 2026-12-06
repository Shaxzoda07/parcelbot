
import os
import django
import logging
import secrets
import string
import asyncio

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.db import transaction
from asgiref.sync import sync_to_async
from django.conf import settings

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    WebAppInfo,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove,
)

from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    MessageHandler,
    ConversationHandler,
    filters,
)

from couriers.models import Courier
from parcels.models import Parcel, ParcelEvent


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

CREATE_NAME, CREATE_PHONE, CREATE_ADDRESS, CREATE_DESCRIPTION = range(4)


MENU = ReplyKeyboardMarkup(
    [
        [
            KeyboardButton("📦 Buyurtma yaratish"),
            KeyboardButton("🔎 Kuzatish"),
        ],
        [
            KeyboardButton("📋 Buyurtmalarim"),
            KeyboardButton("🆘 Support"),
        ],
    ],
    resize_keyboard=True,
    is_persistent=True,
)


STATUS_ACTIONS = {
    "pickup": "picked_up",
    "transit": "in_transit",
    "delivered": "delivered",
    "problem": "problem",
}


def is_admin(uid):
    return uid in settings.ADMIN_IDS


def status_keyboard(parcel):
    pid = parcel.id

    if parcel.status == "accepted":
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "📦 Posilkani oldim",
                    callback_data=f"c:pickup:{pid}",
                )
            ],
            [
                InlineKeyboardButton(
                    "⚠️ Muammo",
                    callback_data=f"c:problem:{pid}",
                )
            ],
        ])

    if parcel.status == "picked_up":
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "🚚 Yo'lga chiqdi",
                    callback_data=f"c:transit:{pid}",
                )
            ],
            [
                InlineKeyboardButton(
                    "⚠️ Muammo",
                    callback_data=f"c:problem:{pid}",
                )
            ],
        ])

    if parcel.status == "in_transit":
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "📍 Manzilga yetib keldi",
                    callback_data=f"c:delivered:{pid}",
                )
            ],
            [
                InlineKeyboardButton(
                    "⚠️ Muammo",
                    callback_data=f"c:problem:{pid}",
                )
            ],
        ])

    return None


# ==============================
# DATABASE FUNCTIONS
# ==============================

@sync_to_async
def get_courier(uid):
    return Courier.objects.filter(
        telegram_id=uid,
        is_active=True,
    ).first()


@sync_to_async
def get_parcel_for_user(code, uid):
    return Parcel.objects.filter(
        tracking_code__iexact=code,
        customer_telegram_id=uid,
    ).first()


@sync_to_async
def get_user_parcels(uid):
    return list(
        Parcel.objects.filter(
            customer_telegram_id=uid,
        ).order_by("-created_at")[:10]
    )


@sync_to_async
def get_parcel_by_id(pid):
    return Parcel.objects.filter(id=pid).first()


@sync_to_async
def create_parcel(uid, name, phone, address, description):
    alphabet = string.ascii_uppercase + string.digits

    while True:
        code = "PT" + "".join(
            secrets.choice(alphabet) for _ in range(8)
        )

        if not Parcel.objects.filter(tracking_code=code).exists():
            break

    parcel = Parcel.objects.create(
        tracking_code=code,
        customer_telegram_id=uid,
        customer_name=name,
        customer_phone=phone,
        destination=address,
        description=description,
        status="created",
    )

    ParcelEvent.objects.create(
        parcel=parcel,
        status="created",
        note="Foydalanuvchi bot orqali buyurtma yaratdi",
        actor_telegram_id=uid,
    )

    return parcel


@sync_to_async
def accept_parcel(pid, uid):
    with transaction.atomic():

        courier = Courier.objects.filter(
            telegram_id=uid,
            is_active=True,
        ).first()

        if not courier:
            return None, "not_courier"

        updated = Parcel.objects.filter(
            id=pid,
            courier__isnull=True,
            status="created",
        ).update(
            courier=courier,
            status="accepted",
        )

        if updated == 0:
            return None, "taken"

        parcel = Parcel.objects.get(id=pid)

        ParcelEvent.objects.create(
            parcel=parcel,
            status="accepted",
            note=f"{courier.full_name} buyurtmani qabul qildi",
            actor_telegram_id=uid,
        )

    return parcel, "success"


@sync_to_async
def change_parcel_status(pid, uid, new_status):
    allowed = {
        "picked_up": ["accepted"],
        "in_transit": ["picked_up"],
        "delivered": ["in_transit"],
        "problem": ["accepted", "picked_up", "in_transit"],
    }

    with transaction.atomic():

        parcel = Parcel.objects.select_for_update().filter(
            id=pid,
            courier__telegram_id=uid,
            courier__is_active=True,
        ).first()

        if not parcel:
            return None

        if parcel.status not in allowed.get(new_status, []):
            return None

        parcel.status = new_status
        parcel.save(update_fields=["status", "updated_at"])

        ParcelEvent.objects.create(
            parcel=parcel,
            status=new_status,
            actor_telegram_id=uid,
        )

    return parcel


@sync_to_async
def cancel_parcel(pid, uid):
    parcel = Parcel.objects.filter(id=pid).first()

    if not parcel:
        return None

    if parcel.status in ("delivered", "cancelled"):
        return None

    parcel.status = "cancelled"
    parcel.save(update_fields=["status", "updated_at"])

    ParcelEvent.objects.create(
        parcel=parcel,
        status="cancelled",
        actor_telegram_id=uid,
        note="Admin buyurtmani bekor qildi",
    )

    return parcel


# ==============================
# START
# ==============================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        uid = update.effective_user.id

        if is_admin(uid):
            text = (
                "👮 Assalomu alaykum, Admin!\n\n"
                "Admin boshqaruv paneliga xush kelibsiz."
            )

        elif await get_courier(uid):
            text = (
                "🚚 Assalomu alaykum, Kuryer!\n\n"
                "Kuryer paneliga xush kelibsiz."
            )

        else:
            text = (
                "Assalomu alaykum! 👋\n\n"
                "📦 Parcel Tracking botiga xush kelibsiz!\n\n"
                "Bu bot orqali:\n"
                "📦 Yangi buyurtma yaratishingiz\n"
                "🔎 Posilkangizni kuzatishingiz\n"
                "📋 Buyurtmalaringizni ko'rishingiz mumkin.\n\n"
                "Quyidagi menyudan foydalaning."
            )

        await update.effective_message.reply_text(
            text,
            reply_markup=MENU,
        )

        if settings.WEBAPP_URL:
            await update.effective_message.reply_text(
                "📱 Mini App orqali ham foydalanishingiz mumkin:",
                reply_markup=InlineKeyboardMarkup([
                    [
                        InlineKeyboardButton(
                            "📦 Mini Appni ochish",
                            web_app=WebAppInfo(url=settings.WEBAPP_URL),
                        )
                    ]
                ]),
            )

    except Exception:
        logging.exception("START XATOSI")


async def help_cmd(update, context):
    await update.effective_message.reply_text(
        "📌 Botdan foydalanish:\n\n"
        "📦 Buyurtma yaratish — yangi buyurtma\n"
        "🔎 Kuzatish — trek-kodni tekshirish\n"
        "📋 Buyurtmalarim — buyurtmalar ro'yxati\n"
        "/track KOD — kod orqali kuzatish\n"
        "/myorders — buyurtmalarim",
        reply_markup=MENU,
    )


# ==============================
# TRACKING
# ==============================

async def show_tracking(update, context, code):
    code = code.strip().upper()

    parcel = await get_parcel_for_user(
        code,
        update.effective_user.id,
    )

    if parcel:
        await update.effective_message.reply_text(
            f"📦 {parcel.tracking_code}\n"
            f"Holati: {parcel.get_status_display()}\n"
            f"Manzil: {parcel.destination or 'Kiritilmagan'}",
            reply_markup=MENU,
        )
    else:
        await update.effective_message.reply_text(
            "❌ Bunday trek-kod topilmadi yoki sizga tegishli emas.",
            reply_markup=MENU,
        )


async def track(update, context):
    if not context.args:
        context.user_data["flow"] = "track"

        await update.effective_message.reply_text(
            "Trek-kodni yuboring (masalan: PT12345678)."
        )
        return

    await show_tracking(
        update,
        context,
        " ".join(context.args),
    )


async def myorders(update, context):
    parcels = await get_user_parcels(
        update.effective_user.id
    )

    if not parcels:
        await update.effective_message.reply_text(
            "Hozircha buyurtmalaringiz yo'q.",
            reply_markup=MENU,
        )
        return

    lines = ["📋 Sizning buyurtmalaringiz:\n"]

    for parcel in parcels:
        lines.append(
            f"📦 {parcel.tracking_code} — "
            f"{parcel.get_status_display()}"
        )

    await update.effective_message.reply_text(
        "\n".join(lines),
        reply_markup=MENU,
    )


# ==============================
# CREATE ORDER
# ==============================

async def begin_create(update, context):
    context.user_data["order"] = {}

    await update.effective_message.reply_text(
        "Ism-familiyangizni kiriting:",
        reply_markup=ReplyKeyboardRemove(),
    )

    return CREATE_NAME


async def create_name(update, context):
    context.user_data["order"]["name"] = update.message.text.strip()

    await update.message.reply_text(
        "Telefon raqamingizni kiriting:"
    )

    return CREATE_PHONE


async def create_phone(update, context):
    context.user_data["order"]["phone"] = update.message.text.strip()

    await update.message.reply_text(
        "Yetkazib berish manzilini kiriting:"
    )

    return CREATE_ADDRESS


async def create_address(update, context):
    context.user_data["order"]["address"] = update.message.text.strip()

    await update.message.reply_text(
        "Posilka haqida qisqacha ma'lumot yozing:"
    )

    return CREATE_DESCRIPTION


async def create_description(update, context):
    data = context.user_data.pop("order", {})
    data["description"] = update.message.text.strip()

    parcel = await create_parcel(
        update.effective_user.id,
        data["name"],
        data["phone"],
        data["address"],
        data["description"],
    )

    await update.message.reply_text(
        f"✅ Buyurtmangiz yaratildi!\n\n"
        f"📦 Trek-kod: {parcel.tracking_code}\n"
        f"📍 Manzil: {parcel.destination}\n"
        f"Holati: {parcel.get_status_display()}\n\n"
        "Admin va kuryerlar buyurtmangizni ko'rishadi.",
        reply_markup=MENU,
    )

    # ADMIN GURUHI

    if settings.ADMIN_GROUP_ID:
        admin_kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "ℹ️ Ma'lumot",
                    callback_data=f"a:detail:{parcel.id}",
                ),
                InlineKeyboardButton(
                    "❌ Bekor qilish",
                    callback_data=f"a:cancel:{parcel.id}",
                ),
            ]
        ])

        try:
            await context.bot.send_message(
                settings.ADMIN_GROUP_ID,
                f"🆕 YANGI BUYURTMA!\n\n"
                f"📦 Trek-kod: {parcel.tracking_code}\n"
                f"👤 Mijoz: {parcel.customer_name}\n"
                f"📞 Telefon: {parcel.customer_phone}\n"
                f"📍 Manzil: {parcel.destination}\n"
                f"📝 Izoh: {parcel.description}\n"
                f"🆔 Telegram ID: {parcel.customer_telegram_id}",
                reply_markup=admin_kb,
            )
        except Exception:
            logging.exception("Admin guruhiga yuborishda xato")

    # COURIER GURUHI

    if settings.COURIER_GROUP_ID:
        courier_kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "✅ Qabul qildim",
                    callback_data=f"c:accept:{parcel.id}",
                )
            ]
        ])

        try:
            await context.bot.send_message(
                settings.COURIER_GROUP_ID,
                f"📦 YANGI BUYURTMA!\n\n"
                f"🔢 Trek-kod: {parcel.tracking_code}\n"
                f"👤 Mijoz: {parcel.customer_name}\n"
                f"📞 Telefon: {parcel.customer_phone}\n"
                f"📍 Manzil: {parcel.destination}\n"
                f"📝 Izoh: {parcel.description}\n\n"
                f"🚚 Buyurtmani olish uchun tugmani bosing.",
                reply_markup=courier_kb,
            )
        except Exception:
            logging.exception("Kuryerlar guruhiga yuborishda xato")

    else:
        logging.error("COURIER_GROUP_ID sozlanmagan!")

    return ConversationHandler.END


async def cancel_create(update, context):
    context.user_data.pop("order", None)

    await update.effective_message.reply_text(
        "Buyurtma yaratish bekor qilindi.",
        reply_markup=MENU,
    )

    return ConversationHandler.END


# ==============================
# TEXT MENU
# ==============================

async def text_menu(update, context):
    text = (update.message.text or "").strip()

    if text == "📦 Buyurtma yaratish":
        return await begin_create(update, context)

    if text == "🔎 Kuzatish":
        context.user_data["flow"] = "track"

        await update.message.reply_text(
            "Trek-kodni yuboring (masalan: PT12345678)."
        )
        return

    if text == "📋 Buyurtmalarim":
        return await myorders(update, context)

    if text == "🆘 Support":
        await update.message.reply_text(
            "🆘 Yordam uchun administratorga murojaat qiling.",
            reply_markup=MENU,
        )
        return

    if context.user_data.get("flow") == "track":
        context.user_data.pop("flow", None)
        return await show_tracking(update, context, text)


# ==============================
# COURIER ACTIONS
# ==============================

async def courier_actions(update, context):
    q = update.callback_query
    await q.answer()

    uid = q.from_user.id

    try:
        _, action, pid = q.data.split(":")
    except ValueError:
        return

    courier = await get_courier(uid)

    if not courier:
        return await q.answer(
            "Siz faol kuryer sifatida ro'yxatdan o'tmagansiz!",
            show_alert=True,
        )

    # BUYURTMANI QABUL QILISH

    if action == "accept":
        parcel, result = await accept_parcel(pid, uid)

        if result == "not_courier":
            return await q.answer(
                "Siz kuryer sifatida ro'yxatdan o'tmagansiz.",
                show_alert=True,
            )

        if result == "taken":
            return await q.answer(
                "❌ Bu buyurtmani boshqa kuryer qabul qilgan!",
                show_alert=True,
            )

        try:
            await q.edit_message_text(
                f"✅ BUYURTMA QABUL QILINDI!\n\n"
                f"📦 Trek-kod: {parcel.tracking_code}\n"
                f"🚚 Kuryer: {courier.full_name}\n"
                f"📍 Manzil: {parcel.destination}"
            )
        except Exception:
            logging.exception("Buyurtma xabarini tahrirlashda xato")

        # HOLATNI BOSHQARISH TUGMALARI

        await context.bot.send_message(
            settings.COURIER_GROUP_ID,
            f"🚚 KURYER BUYURTMANI OLDI!\n\n"
            f"👤 Kuryer: {courier.full_name}\n"
            f"📦 Trek-kod: {parcel.tracking_code}\n"
            f"📞 Telefon: {parcel.customer_phone}\n"
            f"📍 Manzil: {parcel.destination}\n\n"
            f"Holatni quyidagi tugmalar orqali yangilang:",
            reply_markup=status_keyboard(parcel),
        )

        if parcel.customer_telegram_id:
            await context.bot.send_message(
                parcel.customer_telegram_id,
                f"✅ Buyurtmangiz kuryer tomonidan qabul qilindi!\n\n"
                f"📦 Trek-kod: {parcel.tracking_code}\n"
                f"🚚 Kuryer: {courier.full_name}\n"
                f"Tez orada yetkazib berish boshlanadi."
            )

        return

    # STATUS O'ZGARTIRISH

    new_status = STATUS_ACTIONS.get(action)

    if not new_status:
        return

    parcel = await change_parcel_status(
        pid,
        uid,
        new_status,
    )

    if not parcel:
        return await q.answer(
            "Bu amalni bajarib bo'lmaydi. Buyurtma holatini tekshiring.",
            show_alert=True,
        )

    status_text = parcel.get_status_display()

    # MIJOZGA XABAR

    if parcel.customer_telegram_id:

        if new_status == "picked_up":
            message = (
                f"📦 Kuryer posilkangizni oldi!\n\n"
                f"Trek-kod: {parcel.tracking_code}\n"
                f"🚚 Kuryer: {courier.full_name}"
            )

        elif new_status == "in_transit":
            message = (
                f"🚚 Buyurtmangiz yo'lga chiqdi!\n\n"
                f"Trek-kod: {parcel.tracking_code}\n"
                f"📍 Manzil: {parcel.destination}"
            )

        elif new_status == "delivered":
            message = (
                f"🎉 BUYURTMANGIZ MANZILGA YETIB KELDI!\n\n"
                f"📦 Trek-kod: {parcel.tracking_code}\n"
                f"📍 Manzil: {parcel.destination}\n\n"
                f"📩 Iltimos, buyurtmangizni qabul qilib oling!"
            )

        elif new_status == "problem":
            message = (
                f"⚠️ Buyurtmangizda muammo yuz berdi.\n\n"
                f"📦 Trek-kod: {parcel.tracking_code}\n"
                f"Administrator siz bilan bog'lanadi."
            )

        else:
            message = (
                f"📦 {parcel.tracking_code}\n"
                f"Holat: {status_text}"
            )

        try:
            await context.bot.send_message(
                parcel.customer_telegram_id,
                message,
            )
        except Exception:
            logging.exception("Mijozga xabar yuborishda xato")

    # GURUHDA HOLATNI YANGILASH

    next_keyboard = status_keyboard(parcel)

    await q.edit_message_text(
        f"📦 Trek-kod: {parcel.tracking_code}\n"
        f"🚚 Kuryer: {courier.full_name}\n"
        f"✅ Yangi holat: {status_text}",
        reply_markup=next_keyboard,
    )


# ==============================
# ADMIN ACTIONS
# ==============================

async def admin_actions(update, context):
    q = update.callback_query
    await q.answer()

    uid = q.from_user.id

    if not is_admin(uid):
        return await q.answer(
            "Sizda admin huquqi yo'q!",
            show_alert=True,
        )

    try:
        _, action, pid = q.data.split(":")
    except ValueError:
        return

    if action == "detail":
        parcel = await get_parcel_by_id(pid)

        if not parcel:
            return await q.message.reply_text(
                "Buyurtma topilmadi."
            )

        return await q.message.reply_text(
            f"📦 {parcel.tracking_code}\n"
            f"Holat: {parcel.get_status_display()}\n"
            f"Mijoz: {parcel.customer_name}\n"
            f"Telefon: {parcel.customer_phone}\n"
            f"Mijoz ID: {parcel.customer_telegram_id}\n"
            f"Kuryer: {parcel.courier.full_name if parcel.courier else 'Hali olinmagan'}\n"
            f"Manzil: {parcel.destination}"
        )

    if action == "cancel":
        parcel = await cancel_parcel(pid, uid)

        if not parcel:
            return await q.message.reply_text(
                "Buyurtma topilmadi yoki uni bekor qilib bo'lmaydi."
            )

        if parcel.customer_telegram_id:
            try:
                await context.bot.send_message(
                    parcel.customer_telegram_id,
                    f"❌ {parcel.tracking_code} buyurtmangiz bekor qilindi."
                )
            except Exception:
                logging.exception("Bekor qilish xabari yuborilmadi")

        await q.message.reply_text(
            f"❌ {parcel.tracking_code} buyurtmasi bekor qilindi."
        )

        return


# ==============================
# ERROR HANDLER
# ==============================

async def error_handler(update, context):
    logging.error(
        "BOT XATOSI",
        exc_info=context.error,
    )


# ==============================
# MAIN
# ==============================

async def main():
    if not settings.BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN .env faylida ko'rsatilmagan!"
        )

    if not settings.COURIER_GROUP_ID:
        logging.warning(
            "COURIER_GROUP_ID sozlanmagan!"
        )

    app = (
        Application.builder()
        .token(settings.BOT_TOKEN)
        .build()
    )

    create_conv = ConversationHandler(
        entry_points=[
            MessageHandler(
                filters.Regex(r"^📦 Buyurtma yaratish$"),
                begin_create,
            )
        ],
        states={
            CREATE_NAME: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    create_name,
                )
            ],
            CREATE_PHONE: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    create_phone,
                )
            ],
            CREATE_ADDRESS: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    create_address,
                )
            ],
            CREATE_DESCRIPTION: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    create_description,
                )
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel_create)
        ],
        allow_reentry=True,
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("track", track))
    app.add_handler(CommandHandler("myorders", myorders))

    app.add_handler(create_conv)

    app.add_handler(
        CallbackQueryHandler(
            admin_actions,
            pattern=r"^a:",
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            courier_actions,
            pattern=r"^c:",
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            text_menu,
        )
    )

    app.add_error_handler(error_handler)

    logging.info("Telegram bot ishga tushmoqda...")

    await app.initialize()
    await app.start()

    await app.updater.start_polling(
        drop_pending_updates=False
    )

    logging.info("BOT MUVAFFAQIYATLI ISHGA TUSHDI!")

    await asyncio.Event().wait()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Bot to'xtatildi.")

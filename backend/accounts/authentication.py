import hashlib, hmac, json, time
from urllib.parse import parse_qsl
from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from types import SimpleNamespace

def validate_init_data(init_data: str):
    if not settings.BOT_TOKEN or not init_data:
        raise AuthenticationFailed("Telegram autentifikatsiya ma'lumoti topilmadi.")
    data = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = data.pop("hash", None)
    if not received_hash:
        raise AuthenticationFailed("Telegram imzosi mavjud emas.")
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", settings.BOT_TOKEN.encode(), hashlib.sha256).digest()
    calculated = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, received_hash):
        raise AuthenticationFailed("Telegram imzosi noto‘g‘ri.")
    try:
        auth_date = int(data.get("auth_date", "0"))
        user_data = json.loads(data.get("user", "{}"))
        user_id = int(user_data["id"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise AuthenticationFailed("Telegram foydalanuvchi ma'lumoti noto‘g‘ri.")
    if time.time() - auth_date > settings.TELEGRAM_INITDATA_MAX_AGE or auth_date > time.time() + 60:
        raise AuthenticationFailed("Telegram sessiyasi eskirgan. Mini App'ni qayta oching.")
    return SimpleNamespace(id=user_id, telegram_id=user_id, first_name=user_data.get("first_name",""),
                           username=user_data.get("username",""), is_authenticated=True, is_admin=False)

class TelegramInitDataAuthentication(BaseAuthentication):
    def authenticate(self, request):
        raw = request.headers.get("X-Telegram-Init-Data", "")
        if not raw:
            return None
        return validate_init_data(raw), raw

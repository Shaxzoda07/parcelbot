from django.conf import settings
from django.utils import timezone
from datetime import timedelta
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from notifications.models import TrackingRequest
from notifications.services import send_telegram_message
from .models import Parcel, ParcelEvent
from .serializers import ParcelSerializer

class MeView(APIView):
    def get(self, request):
        if getattr(request.user, "telegram_id", 0) in settings.ADMIN_IDS:
            return Response({"role":"admin"})
        from couriers.models import Courier
        if Courier.objects.filter(telegram_id=request.user.telegram_id, is_active=True).exists():
            return Response({"role":"courier"})
        return Response({"role":"user","first_name":request.user.first_name})

class TrackView(APIView):
    def post(self, request):
        code = str(request.data.get("tracking_code","")).strip().upper()
        if not code or len(code) > 40:
            return Response({"detail":"Tracking kodni to‘g‘ri kiriting."}, status=400)
        parcel = Parcel.objects.filter(tracking_code__iexact=code,
                    customer_telegram_id=request.user.telegram_id).first()
        if parcel:
            return Response(ParcelSerializer(parcel).data)
        # Only an owner can see parcel details. Unknown codes create a deduplicated admin request.
        recent = TrackingRequest.objects.filter(telegram_id=request.user.telegram_id,
                    tracking_code=code, created_at__gte=timezone.now()-timedelta(minutes=10)).first()
        if not recent:
            TrackingRequest.objects.create(telegram_id=request.user.telegram_id, tracking_code=code)
            from django.db import IntegrityError
            try:
                pending = Parcel.objects.create(tracking_code=code, customer_telegram_id=request.user.telegram_id,
                                                status="created")
                ParcelEvent.objects.create(parcel=pending, status="created", note="Foydalanuvchi tracking so‘rovi")
            except IntegrityError:
                pending = Parcel.objects.filter(tracking_code=code).first()
            if settings.ADMIN_GROUP_ID and pending:
                from telegram import InlineKeyboardButton, InlineKeyboardMarkup
                kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🚚 Kuryer tayinlash", callback_data=f"a:assign:{pending.id}"),
                     InlineKeyboardButton("ℹ️ Buyurtma ma’lumoti", callback_data=f"a:detail:{pending.id}")],
                    [InlineKeyboardButton("❌ Bekor qilish", callback_data=f"a:cancel:{pending.id}")]
                ])
                send_telegram_message(settings.ADMIN_GROUP_ID,
                    f"🔎 Yangi tracking so‘rovi\\nKod: {code}\\nTelegram ID: {request.user.telegram_id}",
                    reply_markup=kb)
        return Response({"detail":"So‘rovingiz administratorga yuborildi. Buyurtma tasdiqlangach kuzatishingiz mumkin."}, status=404)

class HistoryView(APIView):
    def get(self, request):
        qs = Parcel.objects.filter(customer_telegram_id=request.user.telegram_id).order_by("-created_at")[:30]
        return Response(ParcelSerializer(qs, many=True).data)

urlpatterns_placeholder = None

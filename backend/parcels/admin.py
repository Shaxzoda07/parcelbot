from django.contrib import admin
from .models import Parcel, ParcelEvent
@admin.register(Parcel)
class ParcelAdmin(admin.ModelAdmin):
    list_display = ("tracking_code","status","customer_telegram_id","courier","created_at")
    list_filter = ("status",)
    search_fields = ("tracking_code","customer_name","customer_phone")
    actions = ["mark_accepted","mark_cancelled"]
    @admin.action(description="Tanlangan buyurtmalarni qabul qilish")
    def mark_accepted(self, request, queryset):
        for p in queryset: p.status="accepted"; p.save(); ParcelEvent.objects.create(parcel=p,status=p.status,actor_telegram_id=0)
    @admin.action(description="Tanlangan buyurtmalarni bekor qilish")
    def mark_cancelled(self, request, queryset):
        for p in queryset: p.status="cancelled"; p.save(); ParcelEvent.objects.create(parcel=p,status=p.status,actor_telegram_id=0)
admin.site.register(ParcelEvent)

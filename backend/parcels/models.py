from django.db import models
from django.utils import timezone
from couriers.models import Courier

class Parcel(models.Model):
    STATUSES = [
      ("created","Buyurtma yaratildi"),("accepted","Buyurtma qabul qilindi"),
      ("assigned","Kuryer tayinlandi"),("picked_up","Kuryer posilkani oldi"),
      ("in_transit","Yetkazib berish jarayonida"),("delivered","Yetkazib berildi"),
      ("problem","Muammo yuz berdi"),("cancelled","Bekor qilindi")]
    tracking_code = models.CharField(max_length=40, unique=True, db_index=True)
    customer_telegram_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    customer_name = models.CharField(max_length=160, blank=True)
    customer_phone = models.CharField(max_length=32, blank=True)
    destination = models.TextField(blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUSES, default="created")
    courier = models.ForeignKey(Courier, null=True, blank=True, on_delete=models.SET_NULL, related_name="parcels")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    def __str__(self): return self.tracking_code

class ParcelEvent(models.Model):
    parcel = models.ForeignKey(Parcel, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=20, choices=Parcel.STATUSES)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    actor_telegram_id = models.BigIntegerField(null=True, blank=True)
    class Meta: ordering = ["created_at"]

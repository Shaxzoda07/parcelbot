from django.db import models
class TrackingRequest(models.Model):
    telegram_id = models.BigIntegerField(db_index=True)
    tracking_code = models.CharField(max_length=40, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    notified = models.BooleanField(default=False)
    class Meta: ordering = ["-created_at"]

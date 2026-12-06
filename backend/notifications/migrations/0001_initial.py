from django.db import migrations, models
class Migration(migrations.Migration):
    initial=True
    dependencies=[]
    operations=[migrations.CreateModel(name="TrackingRequest",fields=[
      ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
      ("telegram_id",models.BigIntegerField(db_index=True)),("tracking_code",models.CharField(db_index=True,max_length=40)),
      ("created_at",models.DateTimeField(auto_now_add=True)),("notified",models.BooleanField(default=False))],
      options={"ordering":["-created_at"]})]

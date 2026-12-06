from django.db import migrations, models
class Migration(migrations.Migration):
    initial=True
    dependencies=[]
    operations=[migrations.CreateModel(name="Courier",fields=[
      ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
      ("telegram_id",models.BigIntegerField(unique=True)),("full_name",models.CharField(max_length=160)),
      ("phone",models.CharField(blank=True,max_length=32)),("is_active",models.BooleanField(default=True)),
      ("created_at",models.DateTimeField(auto_now_add=True))])]

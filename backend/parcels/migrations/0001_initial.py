from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone
class Migration(migrations.Migration):
    initial=True
    dependencies=[("couriers","0001_initial")]
    operations=[
      migrations.CreateModel(name="Parcel",fields=[
       ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
       ("tracking_code",models.CharField(db_index=True,max_length=40,unique=True)),
       ("customer_telegram_id",models.BigIntegerField(blank=True,db_index=True,null=True)),
       ("customer_name",models.CharField(blank=True,max_length=160)),("customer_phone",models.CharField(blank=True,max_length=32)),
       ("destination",models.TextField(blank=True)),("description",models.TextField(blank=True)),
       ("status",models.CharField(choices=[("created","Buyurtma yaratildi"),("accepted","Buyurtma qabul qilindi"),("assigned","Kuryer tayinlandi"),("picked_up","Kuryer posilkani oldi"),("in_transit","Yetkazib berish jarayonida"),("delivered","Yetkazib berildi"),("problem","Muammo yuz berdi"),("cancelled","Bekor qilindi")],default="created",max_length=20)),
       ("created_at",models.DateTimeField(default=django.utils.timezone.now)),("updated_at",models.DateTimeField(auto_now=True)),
       ("courier",models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.SET_NULL,related_name="parcels",to="couriers.courier"))]),
      migrations.CreateModel(name="ParcelEvent",fields=[
       ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
       ("status",models.CharField(choices=[("created","Buyurtma yaratildi"),("accepted","Buyurtma qabul qilindi"),("assigned","Kuryer tayinlandi"),("picked_up","Kuryer posilkani oldi"),("in_transit","Yetkazib berish jarayonida"),("delivered","Yetkazib berildi"),("problem","Muammo yuz berdi"),("cancelled","Bekor qilindi")],max_length=20)),
       ("note",models.CharField(blank=True,max_length=255)),("created_at",models.DateTimeField(auto_now_add=True)),
       ("actor_telegram_id",models.BigIntegerField(blank=True,null=True)),
       ("parcel",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="events",to="parcels.parcel"))])]

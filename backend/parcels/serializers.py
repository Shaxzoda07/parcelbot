from rest_framework import serializers
from .models import Parcel, ParcelEvent
class EventSerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="get_status_display", read_only=True)
    class Meta:
        model = ParcelEvent
        fields = ["status","label","note","created_at"]
class ParcelSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    courier_name = serializers.CharField(source="courier.full_name", read_only=True, default=None)
    events = EventSerializer(many=True, read_only=True)
    class Meta:
        model = Parcel
        fields = ["tracking_code","customer_name","destination","description","status","status_label",
                  "courier_name","created_at","updated_at","events"]

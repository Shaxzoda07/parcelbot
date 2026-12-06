from django.urls import path
from .views import MeView, TrackView, HistoryView
urlpatterns = [path("me/",MeView.as_view()),path("track/",TrackView.as_view()),path("history/",HistoryView.as_view())]

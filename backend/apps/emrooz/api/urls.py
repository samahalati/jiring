from django.urls import path

from . import views as v

urlpatterns = [
    path("circles/<uuid:circle_id>/today/", v.TodayView.as_view(), name="today"),
    path("emrooz/weather/", v.WeatherView.as_view(), name="weather"),
]

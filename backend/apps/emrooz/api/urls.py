from django.urls import path

from . import views as v

urlpatterns = [
    path("circles/<uuid:circle_id>/today/", v.TodayView.as_view(), name="today"),
    path("circles/<uuid:circle_id>/calendar/", v.CalendarMonthView.as_view(), name="calendar"),
    path(
        "circles/<uuid:circle_id>/calendar/notes/",
        v.CalendarNoteListView.as_view(),
        name="calendar-notes",
    ),
    path(
        "circles/<uuid:circle_id>/calendar/notes/<uuid:pk>/",
        v.CalendarNoteDetailView.as_view(),
        name="calendar-note",
    ),
    path("emrooz/weather/", v.WeatherView.as_view(), name="weather"),
]

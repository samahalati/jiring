from django.urls import path

from . import views as v

T = "circles/<uuid:circle_id>/trips/"
D = T + "<uuid:trip_id>/"
urlpatterns = [
    path("safar/nowruz/", v.NowruzView.as_view(), name="nowruz"),
    path("safar/packing-suggestions/", v.PackingSuggestView.as_view(), name="packing-suggest"),
    path("safar/places/", v.PlaceSearchView.as_view(), name="place-search"),
    path(T, v.TripListView.as_view(), name="trip-list"),
    path(D, v.TripDetailView.as_view(), name="trip-detail"),
    path(D + "itinerary/", v.ItineraryList.as_view(), name="itinerary-list"),
    path(D + "itinerary/<uuid:pk>/", v.ItineraryDetail.as_view(), name="itinerary-detail"),
    path(D + "packing/", v.PackingList.as_view(), name="packing-list"),
    path(D + "packing/<uuid:pk>/", v.PackingDetail.as_view(), name="packing-detail"),
    path(D + "reservations/", v.ReservationList.as_view(), name="reservation-list"),
    path(D + "reservations/<uuid:pk>/", v.ReservationDetail.as_view(), name="reservation-detail"),
    path(
        D + "reservations/<uuid:pk>/share-cost/",
        v.ReservationShareView.as_view(),
        name="reservation-share",
    ),
    path(D + "polls/", v.PollListView.as_view(), name="poll-list"),
    path(D + "calendar.ics", v.TripCalendarView.as_view(), name="trip-calendar"),
    path(D + "polls/<uuid:pk>/", v.PollDetailView.as_view(), name="poll-detail"),
    path(D + "polls/<uuid:pk>/vote/", v.PollVoteView.as_view(), name="poll-vote"),
    path(D + "polls/<uuid:pk>/close/", v.PollCloseView.as_view(), name="poll-close"),
]

from django.urls import path

from . import views

urlpatterns = [
    path("notifications/", views.NotificationListView.as_view(), name="notification-list"),
    path(
        "notifications/unread-count/", views.UnreadCountView.as_view(), name="notification-unread"
    ),
    path("notifications/push/config/", views.PushConfigView.as_view(), name="push-config"),
    path("notifications/push/", views.PushSubscriptionView.as_view(), name="push-subscription"),
    path("notifications/read/", views.MarkReadView.as_view(), name="notification-read"),
]

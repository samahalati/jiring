from django.urls import path

from . import views

urlpatterns = [
    path(
        "circles/<uuid:circle_id>/settlements/<uuid:settlement_id>/pay/",
        views.PayView.as_view(),
        name="settlement-pay",
    ),
    path("payments/callback/", views.CallbackView.as_view(), name="payment-callback"),
]

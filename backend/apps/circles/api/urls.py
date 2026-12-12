from django.urls import path

from . import views

urlpatterns = [
    path("circles/", views.CircleListView.as_view(), name="circle-list"),
    path("circles/<uuid:circle_id>/", views.CircleDetailView.as_view(), name="circle-detail"),
    path("circles/<uuid:circle_id>/members/", views.MemberListView.as_view(), name="member-list"),
    path(
        "circles/<uuid:circle_id>/invites/", views.InviteCreateView.as_view(), name="invite-create"
    ),
    path(
        "circles/<uuid:circle_id>/members/<uuid:member_id>/",
        views.MemberRoleView.as_view(),
        name="member-role",
    ),
    path("invites/<str:token>/join/", views.InviteJoinView.as_view(), name="invite-join"),
]

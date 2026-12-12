import uuid
from typing import cast

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.circles import selectors, services
from apps.circles.models import Membership
from apps.core.api import validated

from .serializers import (
    CircleSerializer,
    GuestCreateSerializer,
    InviteSerializer,
    JoinSerializer,
    MembershipSerializer,
    RoleSerializer,
)


def _user(request: Request) -> User:
    return cast(User, request.user)


def _member(request: Request, circle_id: uuid.UUID) -> Membership:
    return selectors.membership_of(_user(request), circle_id)


class CircleListView(APIView):
    @extend_schema(responses=CircleSerializer(many=True), tags=["circles"])
    def get(self, request: Request) -> Response:
        return Response(
            CircleSerializer(selectors.circles_for_user(_user(request)), many=True).data
        )

    @extend_schema(request=CircleSerializer, responses={201: CircleSerializer}, tags=["circles"])
    def post(self, request: Request) -> Response:
        circle = services.create_circle(
            owner=_user(request), **validated(CircleSerializer, request)
        )
        return Response(CircleSerializer(circle).data, status=status.HTTP_201_CREATED)


class CircleDetailView(APIView):
    @extend_schema(responses=CircleSerializer, tags=["circles"])
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        member = _member(request, circle_id)
        return Response(CircleSerializer(member.circle).data)


class MemberListView(APIView):
    @extend_schema(responses=MembershipSerializer(many=True), tags=["circles"])
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        member = _member(request, circle_id)
        return Response(
            MembershipSerializer(
                selectors.members_of(member.circle), many=True, context={"request": request}
            ).data
        )

    @extend_schema(
        request=GuestCreateSerializer, responses={201: MembershipSerializer}, tags=["circles"]
    )
    def post(self, request: Request, circle_id: uuid.UUID) -> Response:
        actor = _member(request, circle_id)
        guest = services.add_guest(actor=actor, **validated(GuestCreateSerializer, request))
        return Response(
            MembershipSerializer(guest, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class InviteCreateView(APIView):
    @extend_schema(request=None, responses={201: InviteSerializer}, tags=["circles"])
    def post(self, request: Request, circle_id: uuid.UUID) -> Response:
        actor = _member(request, circle_id)
        invite = services.create_invite(actor=actor)
        return Response(InviteSerializer(invite).data, status=status.HTTP_201_CREATED)


class InviteJoinView(APIView):
    @extend_schema(request=JoinSerializer, responses=MembershipSerializer, tags=["circles"])
    def post(self, request: Request, token: str) -> Response:
        claim = validated(JoinSerializer, request).get("claim_membership_id")
        membership = services.join_with_invite(
            user=_user(request), token=token, claim_membership_id=claim
        )
        return Response(MembershipSerializer(membership, context={"request": request}).data)


class MemberRoleView(APIView):
    @extend_schema(request=RoleSerializer, responses=MembershipSerializer, tags=["circles"])
    def patch(self, request: Request, circle_id: uuid.UUID, member_id: uuid.UUID) -> Response:
        actor = _member(request, circle_id)
        target = selectors.get_member(actor.circle, member_id)
        updated = services.change_role(
            actor=actor, target=target, **validated(RoleSerializer, request)
        )
        return Response(MembershipSerializer(updated, context={"request": request}).data)

from typing import cast

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import services
from apps.accounts.models import User
from apps.core.api import validated

from .serializers import (
    LogoutSerializer,
    OtpRequestSerializer,
    OtpVerifySerializer,
    TokenPairSerializer,
    UserSerializer,
)


class PublicView(APIView):
    """Login endpoints are the only anonymous ones."""

    permission_classes = (AllowAny,)
    authentication_classes = ()


class OtpRequestView(PublicView):
    throttle_scope = "otp"

    @extend_schema(request=OtpRequestSerializer, responses={204: None}, tags=["auth"])
    def post(self, request: Request) -> Response:
        services.request_otp(**validated(OtpRequestSerializer, request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class OtpVerifyView(PublicView):
    throttle_scope = "otp"

    @extend_schema(request=OtpVerifySerializer, responses=TokenPairSerializer, tags=["auth"])
    def post(self, request: Request) -> Response:
        user, tokens = services.verify_otp(**validated(OtpVerifySerializer, request))
        return Response({**tokens, "user": UserSerializer(user).data})


class LogoutView(PublicView):
    """Revoke the refresh token server-side (JWTs are stateless; this is the kill switch)."""

    @extend_schema(request=LogoutSerializer, responses={204: None}, tags=["auth"])
    def post(self, request: Request) -> Response:
        services.logout(**validated(LogoutSerializer, request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    @extend_schema(responses=UserSerializer, tags=["auth"])
    def get(self, request: Request) -> Response:
        return Response(UserSerializer(cast(User, request.user)).data)

    @extend_schema(request=UserSerializer, responses=UserSerializer, tags=["auth"])
    def patch(self, request: Request) -> Response:
        user = services.update_profile(
            cast(User, request.user), **validated(UserSerializer, request)
        )
        return Response(UserSerializer(user).data)

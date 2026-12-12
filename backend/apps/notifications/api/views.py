import uuid
from typing import cast

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.core.api import paginate, paginated_schema, validated
from apps.notifications import push, services
from apps.notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer[Notification]):
    class Meta:
        model = Notification
        fields = ("id", "kind", "title", "body", "data", "read_at", "created_at")


class CountSerializer(serializers.Serializer[None]):
    count = serializers.IntegerField()


class UpdatedSerializer(serializers.Serializer[None]):
    updated = serializers.IntegerField()


class MarkReadSerializer(serializers.Serializer[None]):
    ids = serializers.ListField(child=serializers.UUIDField(), required=False)


def _user(request: Request) -> User:
    return cast(User, request.user)


class NotificationListView(APIView):
    @extend_schema(tags=["notifications"], responses=paginated_schema(NotificationSerializer))
    def get(self, request: Request) -> Response:
        unread = request.query_params.get("unread") == "true"
        return paginate(
            request, services.for_user(_user(request), unread_only=unread), NotificationSerializer
        )


class UnreadCountView(APIView):
    @extend_schema(tags=["notifications"], responses=CountSerializer)
    def get(self, request: Request) -> Response:
        return Response({"count": services.for_user(_user(request), unread_only=True).count()})


class MarkReadView(APIView):
    @extend_schema(tags=["notifications"], request=MarkReadSerializer, responses=UpdatedSerializer)
    def post(self, request: Request) -> Response:
        ids: list[uuid.UUID] | None = validated(MarkReadSerializer, request).get("ids")
        return Response(
            {"updated": services.mark_read(_user(request), ids)}, status=status.HTTP_200_OK
        )


class PushConfigSerializer(serializers.Serializer[None]):
    enabled = serializers.BooleanField()
    public_key = serializers.CharField(help_text="VAPID application server key (base64url)")


class PushKeysSerializer(serializers.Serializer[None]):
    p256dh = serializers.CharField(max_length=200)
    auth = serializers.CharField(max_length=100)


class PushSubscribeSerializer(serializers.Serializer[None]):
    endpoint = serializers.URLField(max_length=500)
    keys = PushKeysSerializer()


class PushUnsubscribeSerializer(serializers.Serializer[None]):
    endpoint = serializers.URLField(max_length=500)


class PushConfigView(APIView):
    @extend_schema(tags=["notifications"], responses=PushConfigSerializer)
    def get(self, request: Request) -> Response:
        key = push.public_key()
        return Response({"enabled": bool(key) and push.get_sender() is not None, "public_key": key})


class PushSubscriptionView(APIView):
    @extend_schema(tags=["notifications"], request=PushSubscribeSerializer, responses={204: None})
    def post(self, request: Request) -> Response:
        data = validated(PushSubscribeSerializer, request)
        services.subscribe_push(
            _user(request),
            endpoint=data["endpoint"],
            p256dh=data["keys"]["p256dh"],
            auth=data["keys"]["auth"],
            user_agent=request.headers.get("User-Agent", ""),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(tags=["notifications"], request=PushUnsubscribeSerializer, responses={204: None})
    def delete(self, request: Request) -> Response:
        data = validated(PushUnsubscribeSerializer, request)
        services.unsubscribe_push(_user(request), data["endpoint"])
        return Response(status=status.HTTP_204_NO_CONTENT)

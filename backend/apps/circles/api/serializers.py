from rest_framework import serializers

from apps.circles.models import Circle, Invite, Membership


class CircleSerializer(serializers.ModelSerializer[Circle]):
    class Meta:
        model = Circle
        fields = ("id", "name", "created_at")
        read_only_fields = ("id", "created_at")


class MembershipSerializer(serializers.ModelSerializer[Membership]):
    display_name = serializers.CharField(read_only=True)
    is_guest = serializers.BooleanField(read_only=True)

    class Meta:
        model = Membership
        fields = ("id", "display_name", "is_guest", "role")


class GuestCreateSerializer(serializers.Serializer[None]):
    name = serializers.CharField(max_length=60)


class InviteSerializer(serializers.ModelSerializer[Invite]):
    class Meta:
        model = Invite
        fields = ("token", "expires_at")


class JoinSerializer(serializers.Serializer[None]):
    claim_membership_id = serializers.UUIDField(required=False)

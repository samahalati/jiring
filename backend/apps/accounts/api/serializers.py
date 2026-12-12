from rest_framework import serializers

from apps.accounts.models import User


class OtpRequestSerializer(serializers.Serializer[None]):
    phone = serializers.CharField(max_length=20)


class OtpVerifySerializer(serializers.Serializer[None]):
    phone = serializers.CharField(max_length=20)
    code = serializers.CharField(min_length=4, max_length=8)


class LogoutSerializer(serializers.Serializer[None]):
    refresh = serializers.CharField()


class UserSerializer(serializers.ModelSerializer[User]):
    class Meta:
        model = User
        fields = ("id", "phone", "display_name")
        read_only_fields = ("id", "phone")


class TokenPairSerializer(serializers.Serializer[None]):
    access = serializers.CharField()
    refresh = serializers.CharField()
    user = UserSerializer()

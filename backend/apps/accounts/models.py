from __future__ import annotations

from typing import Any

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models

from apps.core.models import TimeStampedModel, UUIDModel


class UserManager(BaseUserManager["User"]):
    def create_user(self, phone: str, **extra: Any) -> User:
        user = self.model(phone=phone, **extra)
        user.set_unusable_password()  # OTP-only: there is no password to leak
        user.save(using=self._db)
        return user

    def create_superuser(self, phone: str, password: str | None = None, **extra: Any) -> User:
        extra.update(is_staff=True, is_superuser=True)
        user = self.model(phone=phone, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user


class User(UUIDModel, TimeStampedModel, AbstractBaseUser, PermissionsMixin):
    phone = models.CharField(max_length=16, unique=True, help_text="E.164, e.g. +989121234567")
    display_name = models.CharField(max_length=60, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = UserManager()
    USERNAME_FIELD = "phone"

    def __str__(self) -> str:
        return self.display_name or self.phone

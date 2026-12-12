"""One factory for the trip's simple child resources (itinerary, packing, reservations).

Each is "list + create" and "retrieve + patch + delete", scoped to a trip of the caller's circle
and authorised in `services.save_child`/`delete_child`. DRY: adding a child resource is one line.
"""

from __future__ import annotations

import uuid
from typing import Any, cast

from django.core.exceptions import ObjectDoesNotExist
from django.db import models
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.circles import selectors as circles
from apps.core.api import validated
from apps.core.exceptions import NotFound
from apps.safar import selectors, services
from apps.safar.models import Trip

TAG = ["safar"]


def trip_of(request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID) -> tuple[Any, Trip]:
    me = circles.membership_of(cast(User, request.user), circle_id)
    return me, selectors.get_trip(me.circle, trip_id)


def child_views(
    model: type[models.Model], serializer: Any, related: str
) -> tuple[type[APIView], type[APIView]]:
    """Return (ListCreateView, DetailView) for `trip.<related>`."""
    name = model.__name__

    class ListView(APIView):
        @extend_schema(tags=TAG, operation_id=f"list_{related}", responses=serializer(many=True))
        def get(self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID) -> Response:
            _, trip = trip_of(request, circle_id, trip_id)
            return Response(serializer(getattr(trip, related).all(), many=True).data)

        @extend_schema(
            tags=TAG,
            operation_id=f"create_{name.lower()}",
            request=serializer,
            responses={201: serializer},
        )
        def post(self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID) -> Response:
            me, trip = trip_of(request, circle_id, trip_id)
            item = services.save_child(me, trip, model, validated(serializer, request))  # type: ignore[type-var]
            return Response(serializer(item).data, status=status.HTTP_201_CREATED)

    class DetailView(APIView):
        def _item(
            self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID, pk: uuid.UUID
        ) -> tuple[Any, Trip, Any]:
            me, trip = trip_of(request, circle_id, trip_id)
            try:
                return me, trip, getattr(trip, related).get(pk=pk)
            except ObjectDoesNotExist as exc:
                raise NotFound("پیدا نشد", code=f"{name.lower()}_not_found") from exc

        @extend_schema(
            tags=TAG,
            operation_id=f"update_{name.lower()}",
            request=serializer,
            responses=serializer,
        )
        def patch(
            self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID, pk: uuid.UUID
        ) -> Response:
            me, trip, item = self._item(request, circle_id, trip_id, pk)
            data = validated(serializer, request, partial=True)
            return Response(serializer(services.save_child(me, trip, model, data, item)).data)

        @extend_schema(tags=TAG, operation_id=f"delete_{name.lower()}", responses={204: None})
        def delete(
            self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID, pk: uuid.UUID
        ) -> Response:
            me, _, item = self._item(request, circle_id, trip_id, pk)
            services.delete_child(me, item)
            return Response(status=status.HTTP_204_NO_CONTENT)

    ListView.__name__, DetailView.__name__ = f"{name}ListView", f"{name}DetailView"
    return ListView, DetailView

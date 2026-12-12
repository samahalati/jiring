import uuid
from datetime import date, timedelta
from typing import Any, cast

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.ashpazi import selectors, services
from apps.ashpazi.costing import Costed
from apps.ashpazi.models import MealPlanEntry, Recipe
from apps.circles import selectors as circles
from apps.core.api import validated
from apps.core.exceptions import NotFound, ValidationFailed

from .serializers import (
    BuyInSerializer,
    IngredientSerializer,
    PlanEntryInSerializer,
    PlanEntrySerializer,
    PurchaseSerializer,
    RecipeInSerializer,
    RecipeSerializer,
    ShoppingSerializer,
)

TAG = ["ashpazi"]
RANGE = [
    OpenApiParameter("start", date, required=False),
    OpenApiParameter("end", date, required=False),
]


def _me(request: Request, circle_id: uuid.UUID) -> Any:
    return circles.membership_of(cast(User, request.user), circle_id)


def _int(request: Request, key: str, lo: int, hi: int) -> int | None:
    raw = request.query_params.get(key)
    if raw in (None, ""):
        return None
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValidationFailed(f"{key} نامعتبر است", code=f"bad_{key}") from exc
    if not lo <= value <= hi:
        raise ValidationFailed(f"{key} نامعتبر است", code=f"bad_{key}")
    return value


def _range(request: Request) -> tuple[date, date]:
    """?start&end (ISO dates); default is the coming week."""
    try:
        start = date.fromisoformat(request.query_params.get("start") or date.today().isoformat())
        end = date.fromisoformat(
            request.query_params.get("end") or (start + timedelta(days=6)).isoformat()
        )
    except ValueError as exc:
        raise ValidationFailed("تاریخ نامعتبر است", code="bad_range") from exc
    services.check_range(start, end)
    return start, end


def _recipe_json(recipe: Recipe, c: Costed) -> dict[str, Any]:
    return {
        "id": recipe.pk, "title": recipe.title, "base_servings": recipe.base_servings,
        "minutes": recipe.minutes, "steps": recipe.steps, "is_public": recipe.circle_id is None,
        "servings": c.servings, "total": c.total, "per_serving": c.per_serving,
        "missing": c.missing, "lines": [vars_of(x) for x in c.lines],
    }  # fmt: skip


def vars_of(line: Any) -> dict[str, Any]:
    return {k: getattr(line, k) for k in line.__slots__}


class IngredientListView(APIView):
    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("q", str, required=False)],
        responses=IngredientSerializer(many=True),
    )
    def get(self, request: Request) -> Response:
        qs = selectors.ingredients(request.query_params.get("q", ""))[:200]
        return Response(IngredientSerializer(qs, many=True).data)  # type: ignore[arg-type]


class RecipeListView(APIView):
    @extend_schema(
        tags=TAG,
        parameters=[
            OpenApiParameter("q", str, required=False),
            OpenApiParameter("max_per_serving", int, required=False, description="Rials"),
        ],
        responses=RecipeSerializer(many=True),
    )
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _me(request, circle_id)
        rows = selectors.recipes(
            me.circle,
            q=request.query_params.get("q", ""),
            max_per_serving=_int(request, "max_per_serving", 0, 10**12),
        )
        return Response([_recipe_json(r, c) for r, c in rows])

    @extend_schema(tags=TAG, request=RecipeInSerializer, responses={201: RecipeSerializer})
    def post(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _me(request, circle_id)
        recipe = services.save_recipe(me, **validated(RecipeInSerializer, request))
        recipe = selectors.get_recipe(me.circle, recipe.pk)
        return Response(
            _recipe_json(recipe, selectors.costed(recipe)), status=status.HTTP_201_CREATED
        )


class RecipeDetailView(APIView):
    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("servings", int, required=False)],
        responses=RecipeSerializer,
    )
    def get(self, request: Request, circle_id: uuid.UUID, pk: uuid.UUID) -> Response:
        recipe = selectors.get_recipe(_me(request, circle_id).circle, pk)
        servings = _int(request, "servings", 1, 100)
        return Response(_recipe_json(recipe, selectors.costed(recipe, servings)))

    @extend_schema(tags=TAG, request=RecipeInSerializer, responses=RecipeSerializer)
    def put(self, request: Request, circle_id: uuid.UUID, pk: uuid.UUID) -> Response:
        me = _me(request, circle_id)
        recipe = services.save_recipe(
            me,
            instance=selectors.get_recipe(me.circle, pk),
            **validated(RecipeInSerializer, request),
        )
        recipe = selectors.get_recipe(me.circle, recipe.pk)
        return Response(_recipe_json(recipe, selectors.costed(recipe)))

    @extend_schema(tags=TAG, responses={204: None})
    def delete(self, request: Request, circle_id: uuid.UUID, pk: uuid.UUID) -> Response:
        me = _me(request, circle_id)
        services.delete_recipe(me, selectors.get_recipe(me.circle, pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class PlanView(APIView):
    @extend_schema(tags=TAG, parameters=RANGE, responses=PlanEntrySerializer(many=True))
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        start, end = _range(request)
        rows = selectors.plan(_me(request, circle_id).circle, start, end)
        return Response([_entry_json(e, c) for e, c in rows])

    @extend_schema(tags=TAG, request=PlanEntryInSerializer, responses=PlanEntrySerializer)
    def put(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _me(request, circle_id)
        data = validated(PlanEntryInSerializer, request)
        recipe = selectors.get_recipe(me.circle, data.pop("recipe"))
        entry = services.plan_meal(me, recipe=recipe, **data)
        return Response(_entry_json(entry, selectors.costed(recipe, entry.servings)))


def _entry_json(e: MealPlanEntry, c: Costed) -> dict[str, Any]:
    return {
        "id": e.pk,
        "day": e.day,
        "meal": e.meal,
        "recipe": e.recipe_id,
        "title": e.recipe.title,
        "servings": e.servings,
        "total": c.total,
    }


class PlanEntryView(APIView):
    @extend_schema(tags=TAG, responses={204: None})
    def delete(self, request: Request, circle_id: uuid.UUID, pk: uuid.UUID) -> Response:
        me = _me(request, circle_id)
        try:
            entry = MealPlanEntry.objects.get(pk=pk, circle=me.circle)
        except MealPlanEntry.DoesNotExist as exc:
            raise NotFound("برنامه پیدا نشد", code="entry_not_found") from exc
        services.unplan_meal(me, entry)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ShoppingView(APIView):
    @extend_schema(tags=TAG, parameters=RANGE, responses=ShoppingSerializer)
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        start, end = _range(request)
        listing = selectors.shopping_list(_me(request, circle_id).circle, start, end)
        return Response(ShoppingSerializer(listing).data)  # type: ignore[arg-type]

    @extend_schema(tags=TAG, request=BuyInSerializer, responses={201: PurchaseSerializer})
    def post(self, request: Request, circle_id: uuid.UUID) -> Response:
        purchase = services.buy_groceries(
            _me(request, circle_id), **validated(BuyInSerializer, request)
        )
        return Response(PurchaseSerializer(purchase).data, status=status.HTTP_201_CREATED)  # type: ignore[arg-type]

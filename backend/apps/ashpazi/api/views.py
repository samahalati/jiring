import uuid
from datetime import date, timedelta
from typing import Any, cast

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.ashpazi import crawl, selectors, services
from apps.ashpazi.costing import Costed
from apps.ashpazi.matching import Match
from apps.ashpazi.models import Ingredient, MealPlanEntry, PantryItem, Recipe
from apps.circles import selectors as circles
from apps.core.api import validated
from apps.core.exceptions import NotFound, ValidationFailed

from .serializers import (
    BuyInSerializer,
    CookedSerializer,
    ImportCapabilitiesSerializer,
    ImportInSerializer,
    IngredientSerializer,
    MatchSerializer,
    PantryItemInSerializer,
    PantryItemSerializer,
    PlanEntryInSerializer,
    PlanEntrySerializer,
    PurchaseSerializer,
    RecipeImportSerializer,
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
        "cooked": e.cooked_at is not None,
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


class PlanEntryCookedView(APIView):
    @extend_schema(tags=TAG, request=None, responses={200: CookedSerializer})
    def post(self, request: Request, circle_id: uuid.UUID, pk: uuid.UUID) -> Response:
        me = _me(request, circle_id)
        try:
            entry = MealPlanEntry.objects.get(pk=pk, circle=me.circle)
        except MealPlanEntry.DoesNotExist as exc:
            raise NotFound("برنامه پیدا نشد", code="entry_not_found") from exc
        return Response(services.mark_cooked(me, entry))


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


SCOPE = OpenApiParameter(
    "scope",
    str,
    enum=["mine", "circle"],
    required=False,
    description="mine (default) or the circle's shared pantry",
)


def _scope(request: Request) -> str:
    scope = request.query_params.get("scope", "mine")
    if scope not in ("mine", "circle"):
        raise ValidationFailed("scope نامعتبر است", code="bad_scope")
    return scope


class PantryView(APIView):
    @extend_schema(tags=TAG, parameters=[SCOPE], responses=PantryItemSerializer(many=True))
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _me(request, circle_id)
        items = selectors.pantry(me.circle, _scope(request), me)
        return Response(PantryItemSerializer(items, many=True).data)  # type: ignore[arg-type]

    @extend_schema(tags=TAG, request=PantryItemInSerializer, responses=PantryItemSerializer)
    def put(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _me(request, circle_id)
        data = validated(PantryItemInSerializer, request)
        try:
            ingredient = Ingredient.objects.get(pk=data.pop("ingredient"))
        except Ingredient.DoesNotExist as exc:
            raise ValidationFailed("ماده‌ی نامعتبر", code="unknown_ingredient") from exc
        item = services.set_pantry_item(me, ingredient=ingredient, **data)
        return Response(PantryItemSerializer(item).data)  # type: ignore[arg-type]


class PantryItemView(APIView):
    @extend_schema(tags=TAG, responses={204: None})
    def delete(self, request: Request, circle_id: uuid.UUID, pk: uuid.UUID) -> Response:
        me = _me(request, circle_id)
        try:
            item = PantryItem.objects.get(
                pk=pk, circle=me.circle
            )  # other circles' ids look like 404
        except PantryItem.DoesNotExist as exc:
            raise NotFound("قلم پیدا نشد", code="pantry_item_not_found") from exc
        services.remove_pantry_item(me, item)
        return Response(status=status.HTTP_204_NO_CONTENT)


class WhatCanIMakeView(APIView):
    @extend_schema(
        tags=TAG,
        parameters=[
            SCOPE,
            OpenApiParameter("servings", int, required=False),
            OpenApiParameter(
                "max_missing", int, required=False, description="e.g. 2 = at most two items short"
            ),
        ],
        responses=MatchSerializer(many=True),
    )
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _me(request, circle_id)
        rows = selectors.what_can_i_make(
            me.circle, me, scope=_scope(request),
            servings=_int(request, "servings", 1, 100),
            max_missing=_int(request, "max_missing", 0, 40),
        )  # fmt: skip
        return Response([_match_json(r, m, n) for r, m, n in rows])


def _match_json(recipe: Recipe, m: Match, servings: int) -> dict[str, Any]:
    return {
        "recipe": recipe.pk, "title": recipe.title, "minutes": recipe.minutes, "servings": servings,
        "status": m.status, "covered": m.covered, "total": m.total,
        "missing": [vars_of(x) for x in m.missing], "missing_cost": m.missing_cost,
        "uses_expiring": m.uses_expiring,
    }  # fmt: skip


class RecipeImportListView(APIView):
    @extend_schema(tags=TAG, responses=ImportCapabilitiesSerializer)
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        _me(request, circle_id)
        return Response({"enabled": crawl.enabled(), "can_search": crawl.can_search()})

    @extend_schema(tags=TAG, request=ImportInSerializer, responses={202: RecipeImportSerializer})
    def post(self, request: Request, circle_id: uuid.UUID) -> Response:
        job = services.request_import(
            _me(request, circle_id), **validated(ImportInSerializer, request)
        )
        return Response(RecipeImportSerializer(job).data, status=status.HTTP_202_ACCEPTED)  # type: ignore[arg-type]


class RecipeImportDetailView(APIView):
    @extend_schema(tags=TAG, responses=RecipeImportSerializer)
    def get(self, request: Request, circle_id: uuid.UUID, pk: uuid.UUID) -> Response:
        job = selectors.get_import(_me(request, circle_id).circle, pk)
        return Response(RecipeImportSerializer(job).data)  # type: ignore[arg-type]

from rest_framework import serializers

from apps.ashpazi.models import Ingredient, MealPlanEntry
from apps.core.money import MAX_RIALS


class IngredientSerializer(serializers.Serializer[None]):
    id = serializers.UUIDField()
    name = serializers.CharField()
    unit = serializers.ChoiceField(choices=Ingredient.Unit.choices)
    pack_qty = serializers.IntegerField()
    price = serializers.IntegerField(allow_null=True)
    price_30d = serializers.IntegerField(allow_null=True)


class LineInSerializer(serializers.Serializer[None]):
    ingredient = serializers.UUIDField()
    qty = serializers.IntegerField(min_value=1, max_value=1_000_000)


class RecipeInSerializer(serializers.Serializer[None]):
    title = serializers.CharField(max_length=80)
    base_servings = serializers.IntegerField(min_value=1, max_value=50, default=4)
    minutes = serializers.IntegerField(min_value=1, max_value=1440, default=30)
    steps = serializers.CharField(allow_blank=True, default="", max_length=4000)
    lines = serializers.ListField(child=LineInSerializer(), min_length=1, max_length=40)


class CostedLineSerializer(serializers.Serializer[None]):
    ingredient_id = serializers.UUIDField()
    name = serializers.CharField()
    unit = serializers.ChoiceField(choices=Ingredient.Unit.choices)
    qty = serializers.IntegerField()
    price = serializers.IntegerField(allow_null=True)
    cost = serializers.IntegerField()


class RecipeSerializer(serializers.Serializer[None]):
    id = serializers.UUIDField()
    title = serializers.CharField()
    base_servings = serializers.IntegerField()
    minutes = serializers.IntegerField()
    steps = serializers.CharField()
    is_public = serializers.BooleanField()
    servings = serializers.IntegerField()
    total = serializers.IntegerField()
    per_serving = serializers.IntegerField()
    missing = serializers.ListField(child=serializers.CharField())
    lines = CostedLineSerializer(many=True)


class PlanEntryInSerializer(serializers.Serializer[None]):
    day = serializers.DateField()
    meal = serializers.ChoiceField(choices=MealPlanEntry.Meal.choices)
    recipe = serializers.UUIDField()
    servings = serializers.IntegerField(min_value=1, max_value=100, default=4)


class PlanEntrySerializer(serializers.Serializer[None]):
    id = serializers.UUIDField()
    day = serializers.DateField()
    meal = serializers.ChoiceField(choices=MealPlanEntry.Meal.choices)
    recipe = serializers.UUIDField()
    title = serializers.CharField()
    servings = serializers.IntegerField()
    total = serializers.IntegerField()


class ShoppingRowSerializer(serializers.Serializer[None]):
    ingredient = serializers.UUIDField()
    name = serializers.CharField()
    unit = serializers.ChoiceField(choices=Ingredient.Unit.choices)
    qty = serializers.IntegerField()
    price = serializers.IntegerField(allow_null=True)
    cost = serializers.IntegerField()


class PurchaseSerializer(serializers.Serializer[None]):
    id = serializers.UUIDField()
    amount = serializers.IntegerField()
    expense = serializers.UUIDField(source="expense_id", allow_null=True)


class ShoppingSerializer(serializers.Serializer[None]):
    start = serializers.DateField()
    end = serializers.DateField()
    rows = ShoppingRowSerializer(many=True)
    total = serializers.IntegerField()
    missing = serializers.ListField(child=serializers.CharField())
    purchase = PurchaseSerializer(allow_null=True)


class BuyInSerializer(serializers.Serializer[None]):
    start = serializers.DateField()
    end = serializers.DateField()
    amount = serializers.IntegerField(
        min_value=1, max_value=MAX_RIALS, required=False, allow_null=True
    )

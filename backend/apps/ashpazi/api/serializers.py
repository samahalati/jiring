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
    cooked = serializers.BooleanField()


class CookedLineSerializer(serializers.Serializer[None]):
    ingredient = serializers.CharField()
    unit = serializers.ChoiceField(choices=Ingredient.Unit.choices)
    qty = serializers.IntegerField()


class CookedSerializer(serializers.Serializer[None]):
    used = CookedLineSerializer(many=True)
    short = CookedLineSerializer(many=True, help_text="not in the pantry, so nothing was deducted")


class ShoppingRowSerializer(serializers.Serializer[None]):
    ingredient = serializers.UUIDField()
    name = serializers.CharField()
    unit = serializers.ChoiceField(choices=Ingredient.Unit.choices)
    need = serializers.IntegerField()
    have = serializers.IntegerField()
    qty = serializers.IntegerField(help_text="still to buy")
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
    covered = serializers.ListField(child=serializers.CharField())
    total = serializers.IntegerField()
    missing = serializers.ListField(child=serializers.CharField())
    purchase = PurchaseSerializer(allow_null=True)


class BuyInSerializer(serializers.Serializer[None]):
    start = serializers.DateField()
    end = serializers.DateField()
    amount = serializers.IntegerField(
        min_value=1, max_value=MAX_RIALS, required=False, allow_null=True
    )


class PantryItemInSerializer(serializers.Serializer[None]):
    ingredient = serializers.UUIDField()
    qty = serializers.IntegerField(min_value=1, max_value=1_000_000)
    expires_on = serializers.DateField(required=False, allow_null=True)
    shared = serializers.BooleanField(default=True)


class PantryItemSerializer(serializers.Serializer[None]):
    id = serializers.UUIDField()
    ingredient = serializers.UUIDField(source="ingredient_id")
    name = serializers.CharField(source="ingredient.name")
    unit = serializers.ChoiceField(choices=Ingredient.Unit.choices, source="ingredient.unit")
    qty = serializers.IntegerField()
    expires_on = serializers.DateField(allow_null=True)
    shared = serializers.BooleanField()
    owner = serializers.UUIDField(source="owner_id")


class MissingSerializer(serializers.Serializer[None]):
    ingredient_id = serializers.UUIDField()
    name = serializers.CharField()
    unit = serializers.ChoiceField(choices=Ingredient.Unit.choices)
    qty = serializers.IntegerField()
    cost = serializers.IntegerField()


class MatchSerializer(serializers.Serializer[None]):
    recipe = serializers.UUIDField()
    title = serializers.CharField()
    minutes = serializers.IntegerField()
    servings = serializers.IntegerField()
    status = serializers.ChoiceField(choices=["ready", "almost", "far"])
    covered = serializers.IntegerField()
    total = serializers.IntegerField()
    missing = MissingSerializer(many=True)
    missing_cost = serializers.IntegerField()
    uses_expiring = serializers.ListField(child=serializers.CharField())


class ImportInSerializer(serializers.Serializer[None]):
    query = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    url = serializers.URLField(max_length=500, required=False, allow_blank=True, default="")


class ImportCapabilitiesSerializer(serializers.Serializer[None]):
    enabled = serializers.BooleanField()
    can_search = serializers.BooleanField()


class ImportCandidateSerializer(serializers.Serializer[None]):
    title = serializers.CharField()
    url = serializers.URLField()


class DraftLineSerializer(serializers.Serializer[None]):
    ingredient = serializers.UUIDField()
    name = serializers.CharField()
    unit = serializers.ChoiceField(choices=Ingredient.Unit.choices)
    qty = serializers.IntegerField()
    approx = serializers.BooleanField(help_text="Converted between weight and volume: check it")
    text = serializers.CharField()


class DraftUnmatchedSerializer(serializers.Serializer[None]):
    text = serializers.CharField()
    reason = serializers.ChoiceField(choices=["no_ingredient", "no_quantity", "unit_mismatch"])


class DraftSerializer(serializers.Serializer[None]):
    title = serializers.CharField()
    base_servings = serializers.IntegerField()
    minutes = serializers.IntegerField()
    steps = serializers.CharField(allow_blank=True)
    source_url = serializers.URLField()
    lines = DraftLineSerializer(many=True)
    unmatched = DraftUnmatchedSerializer(many=True)


class RecipeImportSerializer(serializers.Serializer[None]):
    id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=["pending", "ready", "failed"])
    query = serializers.CharField(allow_blank=True)
    url = serializers.CharField(allow_blank=True)
    candidates = ImportCandidateSerializer(many=True)
    draft = DraftSerializer(allow_null=True)
    error = serializers.CharField(allow_blank=True)

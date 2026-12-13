from django.urls import path

from . import views as v

C = "circles/<uuid:circle_id>/"
urlpatterns = [
    path("ashpazi/ingredients/", v.IngredientListView.as_view(), name="ingredient-list"),
    path(C + "recipes/", v.RecipeListView.as_view(), name="recipe-list"),
    path(C + "recipes/<uuid:pk>/", v.RecipeDetailView.as_view(), name="recipe-detail"),
    path(C + "recipe-imports/", v.RecipeImportListView.as_view(), name="recipe-import-list"),
    path(C + "recipe-imports/<uuid:pk>/", v.RecipeImportDetailView.as_view(), name="recipe-import"),
    path(C + "meal-plan/", v.PlanView.as_view(), name="meal-plan"),
    path(C + "meal-plan/<uuid:pk>/", v.PlanEntryView.as_view(), name="meal-plan-entry"),
    path(C + "meal-plan/<uuid:pk>/cooked/", v.PlanEntryCookedView.as_view(), name="meal-cooked"),
    path(C + "pantry/", v.PantryView.as_view(), name="pantry"),
    path(C + "pantry/<uuid:pk>/", v.PantryItemView.as_view(), name="pantry-item"),
    path(C + "what-can-i-make/", v.WhatCanIMakeView.as_view(), name="what-can-i-make"),
    path(C + "shopping/", v.ShoppingView.as_view(), name="shopping"),
]

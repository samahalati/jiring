from django.urls import path

from . import views as v

C = "circles/<uuid:circle_id>/"
urlpatterns = [
    path("ashpazi/ingredients/", v.IngredientListView.as_view(), name="ingredient-list"),
    path(C + "recipes/", v.RecipeListView.as_view(), name="recipe-list"),
    path(C + "recipes/<uuid:pk>/", v.RecipeDetailView.as_view(), name="recipe-detail"),
    path(C + "meal-plan/", v.PlanView.as_view(), name="meal-plan"),
    path(C + "meal-plan/<uuid:pk>/", v.PlanEntryView.as_view(), name="meal-plan-entry"),
    path(C + "shopping/", v.ShoppingView.as_view(), name="shopping"),
]

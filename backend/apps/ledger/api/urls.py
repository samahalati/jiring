from django.urls import path

from . import views as v

C = "circles/<uuid:circle_id>/"
urlpatterns = [
    path("meta/split-kinds/", v.SplitKindsView.as_view(), name="split-kinds"),
    path(C + "expenses/", v.ExpenseListView.as_view(), name="expense-list"),
    path(C + "expenses/export.csv", v.ExpenseExportView.as_view(), name="expense-export"),
    path(C + "expenses/<uuid:expense_id>/", v.ExpenseDetailView.as_view(), name="expense-detail"),
    path(C + "recurring/", v.RecurringListView.as_view(), name="recurring-list"),
    path(
        C + "recurring/<uuid:recurring_id>/",
        v.RecurringDetailView.as_view(),
        name="recurring-detail",
    ),
    path(C + "budgets/", v.BudgetListView.as_view(), name="budgets"),
    path(C + "budgets/<str:category>/", v.BudgetDetailView.as_view(), name="budget-detail"),
    path(C + "balances/", v.BalanceView.as_view(), name="balances"),
    path(C + "settle-up/", v.SettleUpPlanView.as_view(), name="settle-up"),
    path(C + "summary/", v.SummaryView.as_view(), name="summary"),
    path(C + "settlements/", v.SettlementListView.as_view(), name="settlement-list"),
    path(
        C + "settlements/<uuid:settlement_id>/confirm/",
        v.SettlementActionView.as_view(action="confirm"),
        name="settlement-confirm",
    ),
    path(
        C + "settlements/<uuid:settlement_id>/reject/",
        v.SettlementActionView.as_view(action="reject"),
        name="settlement-reject",
    ),
]

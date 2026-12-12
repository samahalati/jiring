from dataclasses import dataclass

from apps.core.events import DomainEvent


@dataclass(frozen=True)
class ExpenseAdded(DomainEvent):
    type = "ledger.expense_added"
    circle_id: str
    expense_id: str
    description: str
    amount: int
    actor_id: str
    participant_ids: list[str]


@dataclass(frozen=True)
class ExpenseVoided(DomainEvent):
    type = "ledger.expense_voided"
    circle_id: str
    expense_id: str
    description: str
    actor_id: str
    participant_ids: list[str]


@dataclass(frozen=True)
class SettlementRecorded(DomainEvent):
    type = "ledger.settlement_recorded"
    circle_id: str
    settlement_id: str
    sender_id: str
    receiver_id: str
    amount: int


@dataclass(frozen=True)
class SettlementConfirmed(DomainEvent):
    type = "ledger.settlement_confirmed"
    circle_id: str
    settlement_id: str
    sender_id: str
    receiver_id: str
    amount: int


@dataclass(frozen=True)
class RecurringPaused(DomainEvent):
    type = "ledger.recurring_paused"
    circle_id: str
    recurring_id: str
    description: str
    owner_id: str


@dataclass(frozen=True)
class BudgetThresholdReached(DomainEvent):
    type = "ledger.budget_threshold_reached"
    circle_id: str
    category: str
    level: int
    spent: int
    limit: int
    period: str
    participant_ids: list[str]

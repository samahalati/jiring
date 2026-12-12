"""Outbox subscribers: turn domain events into in-app notifications. The ledger never imports this
module, so it stays unaware of who is listening (dependency inversion via the event bus)."""

from typing import Any

from apps.circles.events import MemberJoined
from apps.circles.models import Membership
from apps.core.events import subscribe
from apps.core.money import Money
from apps.ledger.budgets import CATEGORY_FA
from apps.ledger.events import (
    BudgetThresholdReached,
    ExpenseAdded,
    ExpenseVoided,
    RecurringPaused,
    SettlementConfirmed,
    SettlementRecorded,
)

from .services import notify_members


def _toman(rials: int) -> str:
    return Money(rials).format_toman()


@subscribe(ExpenseAdded.type)
def expense_added(p: dict[str, Any]) -> None:
    notify_members(
        p["participant_ids"], event_id=p["event_id"], kind="expense_added", exclude=p["actor_id"],
        title=f"هزینه‌ی جدید: {p['description']}", body=_toman(p["amount"]),
        data={"circle_id": p["circle_id"], "expense_id": p["expense_id"]},
    )  # fmt: skip


@subscribe(ExpenseVoided.type)
def expense_voided(p: dict[str, Any]) -> None:
    notify_members(
        p["participant_ids"], event_id=p["event_id"], kind="expense_voided", exclude=p["actor_id"],
        title=f"هزینه باطل شد: {p['description']}",
        data={"circle_id": p["circle_id"], "expense_id": p["expense_id"]},
    )  # fmt: skip


@subscribe(BudgetThresholdReached.type)
def budget_threshold(p: dict[str, Any]) -> None:
    name = CATEGORY_FA.get(p["category"], p["category"])
    over = p["level"] >= 100
    notify_members(
        p["participant_ids"], event_id=p["event_id"], kind="budget_alert",
        title=f"بودجه‌ی {name} {'تمام شد' if over else 'رو به پایان است'}",
        body=f"{_toman(p['spent'])} از {_toman(p['limit'])} این ماه خرج شده",
        data={"circle_id": p["circle_id"], "category": p["category"], "level": p["level"]},
    )  # fmt: skip


@subscribe(SettlementRecorded.type)
def settlement_recorded(p: dict[str, Any]) -> None:
    notify_members(
        [p["receiver_id"]], event_id=p["event_id"], kind="settlement_pending",
        title="پرداخت منتظر تأیید شماست", body=_toman(p["amount"]),
        data={"circle_id": p["circle_id"], "settlement_id": p["settlement_id"]},
    )  # fmt: skip


@subscribe(SettlementConfirmed.type)
def settlement_confirmed(p: dict[str, Any]) -> None:
    notify_members(
        [p["sender_id"]], event_id=p["event_id"], kind="settlement_confirmed",
        title="پرداخت شما تأیید شد", body=_toman(p["amount"]),
        data={"circle_id": p["circle_id"], "settlement_id": p["settlement_id"]},
    )  # fmt: skip


@subscribe(MemberJoined.type)
def member_joined(p: dict[str, Any]) -> None:
    owners = Membership.objects.filter(circle_id=p["circle_id"], role=Membership.Role.OWNER)
    notify_members(
        [str(o.pk) for o in owners], event_id=p["event_id"], kind="member_joined",
        title="عضو جدید به حلقه پیوست", data={"circle_id": p["circle_id"]},
    )  # fmt: skip


# Safar events are matched by their type string: notifications sits beside safar in the layering,
# so it must not import it (the event bus is the only coupling).
@subscribe("safar.trip_created")
def trip_created(p: dict[str, Any]) -> None:
    notify_members(
        p["participant_ids"], event_id=p["event_id"], kind="trip_created", exclude=p["actor_id"],
        title=f"سفر جدید: {p['title']}",
        data={"circle_id": p["circle_id"], "trip_id": p["trip_id"]},
    )  # fmt: skip


@subscribe("safar.poll_created")
def poll_created(p: dict[str, Any]) -> None:
    notify_members(
        p["participant_ids"], event_id=p["event_id"], kind="poll_created", exclude=p["actor_id"],
        title="نظرسنجی جدید برای سفر", body=p["question"],
        data={"circle_id": p["circle_id"], "trip_id": p["trip_id"]},
    )  # fmt: skip


@subscribe("safar.reservation_shared")
def reservation_shared(p: dict[str, Any]) -> None:
    notify_members(
        p["participant_ids"],
        event_id=p["event_id"],
        kind="reservation_shared",
        exclude=p["actor_id"],
        title=f"سهم شما از «{p['title']}» ثبت شد",
        body=_toman(p["amount"]),
        data={"circle_id": p["circle_id"], "trip_id": p["trip_id"]},
    )  # fmt: skip


@subscribe("ashpazi.groceries_bought")
def groceries_bought(p: dict[str, Any]) -> None:
    notify_members(
        p["participant_ids"],
        event_id=p["event_id"],
        kind="groceries_bought",
        exclude=p["actor_id"],
        title="خرید مواد غذایی ثبت شد",
        body=_toman(p["amount"]),
        data={"circle_id": p["circle_id"]},
    )


@subscribe(RecurringPaused.type)
def recurring_paused(p: dict[str, Any]) -> None:
    notify_members(
        [p["owner_id"]], event_id=p["event_id"], kind="recurring_paused",
        title=f"هزینه‌ی تکرارشونده متوقف شد: {p['description']}",
        body="یکی از اعضا دیگر در حلقه نیست یا دسترسی تغییر کرده؛ بازبینی کنید.",
        data={"circle_id": p["circle_id"], "recurring_id": p["recurring_id"]},
    )  # fmt: skip

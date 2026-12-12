from __future__ import annotations

from django.db import transaction

from apps.circles.models import Membership
from apps.core.exceptions import NotFound, PermissionDenied
from apps.core.money import Money
from apps.ledger import services as ledger
from apps.ledger.models import Settlement

from .gateways import PaymentFailed, PaymentGateway, get_gateway
from .models import Payment


def start_payment(
    actor: Membership,
    settlement: Settlement,
    *,
    callback_url: str,
    gateway: PaymentGateway | None = None,
) -> str:
    """Begin paying a settlement online. Only the sender pays; returns the bank redirect URL."""
    gateway = gateway or get_gateway()
    if settlement.sender_id != actor.pk:
        raise PermissionDenied("فقط پرداخت‌کننده می‌تواند آنلاین پرداخت کند")
    if settlement.status != Settlement.Status.PENDING:
        raise NotFound("این تسویه دیگر قابل پرداخت نیست", code="settlement_closed")
    started = gateway.start(
        amount=Money(settlement.amount), description="تسویه حساب جیرینگ", callback_url=callback_url
    )
    Payment.objects.create(
        settlement=settlement,
        gateway=gateway.name,
        authority=started.authority,
        amount=settlement.amount,
    )
    return started.redirect_url


@transaction.atomic
def complete_payment(authority: str, *, ok: bool, gateway: PaymentGateway | None = None) -> Payment:
    """Bank callback. Verifies server-side (never trust the redirect), then confirms the settlement.
    Idempotent: a second callback for a paid payment changes nothing."""
    gateway = gateway or get_gateway()
    try:
        payment = (
            Payment.objects.select_for_update()
            .select_related("settlement")
            .get(authority=authority)
        )
    except Payment.DoesNotExist as exc:
        raise NotFound("پرداخت پیدا نشد", code="payment_not_found") from exc
    if payment.status != Payment.Status.INITIATED:
        return payment
    try:
        if not ok:
            raise PaymentFailed("پرداخت لغو شد")
        payment.ref_id = gateway.verify(authority=authority, amount=Money(payment.amount))
    except PaymentFailed:
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status", "updated_at"])
        return payment
    payment.status = Payment.Status.PAID
    payment.save(update_fields=["status", "ref_id", "updated_at"])
    settlement = payment.settlement
    settlement.method = Settlement.Method.GATEWAY
    settlement.save(update_fields=["method", "updated_at"])
    ledger.confirm_verified_payment(settlement)
    return payment

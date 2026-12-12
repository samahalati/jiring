"""Minimum-cash-flow settlement: turn net balances into the fewest payments.

Greedy: repeatedly make the biggest debtor pay the biggest creditor. At most n-1 transfers for n
people with a non-zero balance (each transfer zeroes at least one person). Pure and deterministic.
"""

from __future__ import annotations

import heapq
from collections.abc import Hashable, Mapping
from dataclasses import dataclass

from apps.core.money import Money


@dataclass(frozen=True)
class Transfer[K: Hashable]:
    sender: K
    receiver: K
    amount: Money


def plan[K: Hashable](balances: Mapping[K, Money]) -> list[Transfer[K]]:
    """`balances[m] > 0` means the group owes m; `< 0` means m owes the group."""
    if sum(b.rials for b in balances.values()) != 0:
        raise ValueError("balances must sum to zero")
    order = {k: i for i, k in enumerate(balances)}  # stable tie-break
    creditors = [(-b.rials, order[k], k) for k, b in balances.items() if b.rials > 0]
    debtors = [(b.rials, order[k], k) for k, b in balances.items() if b.rials < 0]
    heapq.heapify(creditors)
    heapq.heapify(debtors)
    transfers: list[Transfer[K]] = []
    while creditors and debtors:
        c_neg, c_i, creditor = heapq.heappop(creditors)
        d_neg, d_i, debtor = heapq.heappop(debtors)
        pay = min(-c_neg, -d_neg)
        transfers.append(Transfer(debtor, creditor, Money(pay)))
        if -c_neg > pay:
            heapq.heappush(creditors, (c_neg + pay, c_i, creditor))
        if -d_neg > pay:
            heapq.heappush(debtors, (d_neg + pay, d_i, debtor))
    return transfers

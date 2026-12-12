from dataclasses import dataclass

from apps.core.events import DomainEvent


@dataclass(frozen=True)
class TripCreated(DomainEvent):
    type = "safar.trip_created"
    circle_id: str
    trip_id: str
    title: str
    actor_id: str
    participant_ids: list[str]


@dataclass(frozen=True)
class PollCreated(DomainEvent):
    type = "safar.poll_created"
    circle_id: str
    trip_id: str
    question: str
    actor_id: str
    participant_ids: list[str]


@dataclass(frozen=True)
class ReservationShared(DomainEvent):
    type = "safar.reservation_shared"
    circle_id: str
    trip_id: str
    title: str
    amount: int
    actor_id: str
    participant_ids: list[str]

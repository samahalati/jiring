from dataclasses import dataclass

from apps.core.events import DomainEvent


@dataclass(frozen=True)
class CircleCreated(DomainEvent):
    type = "circles.circle_created"
    circle_id: str
    owner_id: str


@dataclass(frozen=True)
class MemberJoined(DomainEvent):
    type = "circles.member_joined"
    circle_id: str
    membership_id: str
    claimed_guest: bool

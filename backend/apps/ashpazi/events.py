from dataclasses import dataclass

from apps.core.events import DomainEvent


@dataclass(frozen=True)
class GroceriesBought(DomainEvent):
    type = "ashpazi.groceries_bought"
    circle_id: str
    amount: int
    actor_id: str
    participant_ids: list[str]

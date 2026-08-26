from dataclasses import dataclass, field
from typing import Dict, List, Optional

@dataclass
class Player:
    user_id: int
    name: str
    username: Optional[str] = None

@dataclass
class GameState:
    chat_id: int
    host_id: int
    status: str = "joining"
    mode: Optional[int] = None
    players: Dict[str, dict] = field(default_factory=dict)
    active_ids: List[int] = field(default_factory=list)
    bench: List[int] = field(default_factory=list)
    scores: Dict[str, int] = field(default_factory=dict)

    # Each player's six-role cycle history.
    rotation_history: Dict[str, List[str]] = field(default_factory=dict)

    # Previous same-role partners, used to reduce repeated pairs in Mode 12.
    previous_role_partners: Dict[str, List[int]] = field(default_factory=dict)

    current_round: int = 0
    current_roles: Dict[str, str] = field(default_factory=dict)
    police_votes: Dict[str, Optional[int]] = field(default_factory=dict)

    phase: str = "joining"
    join_deadline: Optional[float] = None
    vote_deadline: Optional[float] = None
    winner_ids: List[int] = field(default_factory=list)

    def score(self, user_id: int) -> int:
        return int(self.scores.get(str(user_id), 0))

    def set_score(self, user_id: int, value: int):
        self.scores[str(user_id)] = int(value)

    def to_dict(self):
        return self.__dict__.copy()

    @classmethod
    def from_dict(cls, data):
        return cls(**data)

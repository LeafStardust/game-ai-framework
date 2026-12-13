"""Canonical public-state frame and episode ownership semantics for Phase R."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from games.balatro.card import BalatroCard
from games.balatro.env.public_observation import mask_stone_base_identity, public_observation_state
from games.balatro.state import BalatroState


class RunStatus(str, Enum):
    RUNNING = "RUNNING"
    ANTE_8_WIN = "ANTE_8_WIN"
    LOSS = "LOSS"

    @property
    def terminal(self) -> bool:
        return self is not RunStatus.RUNNING


class TurnOwner(str, Enum):
    AGENT = "AGENT"
    TACTICAL_POLICY = "TACTICAL_POLICY"
    ENVIRONMENT = "ENVIRONMENT"
    TERMINAL = "TERMINAL"


@dataclass(frozen=True)
class EnvStateFrame:
    """R0 wrapper around the existing canonical Balatro state."""

    state: BalatroState
    status: RunStatus = RunStatus.RUNNING
    owner: TurnOwner = TurnOwner.AGENT
    info: dict[str, Any] = field(default_factory=dict)
    pending_double_tags: int = 0
    pack_choices: tuple[Any, ...] = ()
    pack_choices_remaining: int = 0
    pending_investment_tags: int = 0
    offered_tag_payout: int | None = None
    arcana_target_selection: tuple[int, ...] | None = None
    held_arcana_target_selection: tuple[int, ...] | None = None

    def __post_init__(self) -> None:
        if type(self.pack_choices_remaining) is not int or not (
            0 <= self.pack_choices_remaining <= len(self.pack_choices)
        ):
            raise ValueError("remaining pack picks require exact visible choices")
        if self.pack_choices and self.state.phase not in {"BUFFOON_PACK", "PLANET_PACK", "SPECTRAL_PACK", "STANDARD_PACK", "TAROT_PACK"}:
            raise ValueError("visible pack choices require a supported pack phase")
        if self.state.phase == "STANDARD_PACK":
            # The face of a Stone offer exposes its modifiers but no rank or suit.
            choices = tuple(
                mask_stone_base_identity(card)
                if isinstance(card, BalatroCard) and card.is_stone
                else card
                for card in self.pack_choices
            )
            object.__setattr__(self, "pack_choices", choices)
        if type(self.pending_double_tags) is not int or self.pending_double_tags < 0:
            raise ValueError("pending Double Tags require a nonnegative integer count")
        if type(self.pending_investment_tags) is not int or self.pending_investment_tags < 0:
            raise ValueError("pending Investment Tags require a nonnegative integer count")
        if self.offered_tag_payout is not None and (
            self.state.phase != "BLIND_SELECT"
            or type(self.offered_tag_payout) is not int
            or self.offered_tag_payout < 0
        ):
            raise ValueError("offered Tag payout requires an exact blind-choice value")
        if self.status.terminal and self.owner is not TurnOwner.TERMINAL:
            raise ValueError("terminal frame must be owned by TERMINAL")
        if not self.status.terminal and self.owner is TurnOwner.TERMINAL:
            raise ValueError("non-terminal frame cannot be owned by TERMINAL")

    def observation(self) -> BalatroState:
        """Return an isolated policy-safe observation.

        Internal exact mechanics may retain hidden physical card identity. The
        policy boundary masks any face-down hand identity before exposure.
        """

        return public_observation_state(self.state)

    def encoded_observation(self):
        """Return the versioned fixed-shape policy representation."""
        from games.balatro.env.observation_encoding import encode_public_observation

        return encode_public_observation(self)


@dataclass(frozen=True)
class BackendStep:
    frame: EnvStateFrame
    reward: float = 0.0
    truncated: bool = False

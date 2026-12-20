"""
CoordinatorAgent: synchronization of the decentralized architecture.

It only coordinates: it runs rounds and waits, at a barrier, until every
participant has acknowledged the round before the next one can start.

It never chooses the actions of the trucks. By design it keeps only the
identifiers of its participants (never the TruckAgent or Truck objects) and
has no assignment method: collection decisions belong to the TruckAgents.
"""

from __future__ import annotations

from .base_agent import AgentState, AgentType, BaseAgent


class CoordinatorAgent(BaseAgent):
    """Synchronization barrier with ACK handling."""

    def __init__(self, agent_id: str = "Coordinator_Agent"):
        super().__init__(agent_id)

        self._participant_ids: set[str] = set()
        self._pending: set[str] = set()
        self.round_number = 0

    @property
    def agent_type(self) -> AgentType:
        return AgentType.COORDINATOR

    @property
    def participant_ids(self) -> list[str]:
        return sorted(self._participant_ids)

    @property
    def pending_agent_ids(self) -> list[str]:
        """Participants whose ACK is still awaited for the current round."""

        return sorted(self._pending)

    @property
    def barrier_reached(self) -> bool:
        """True once a round was started and all ACKs were received."""

        return self.round_number > 0 and not self._pending

    def register_participant(self, agent: BaseAgent) -> None:
        """Register an agent to synchronize (only its identifier is kept)."""

        if not isinstance(agent, BaseAgent):
            raise TypeError("agent must be a BaseAgent")

        if agent.agent_id == self.agent_id:
            raise ValueError("The coordinator cannot register itself.")

        self._participant_ids.add(agent.agent_id)

    def _refresh_state(self) -> None:
        self.state = AgentState.BUSY if self._pending else AgentState.IDLE

    def start_round(self) -> int:
        """Start a new round; refused while the barrier is not reached."""

        if self._pending:
            raise RuntimeError(
                "Barrier not reached, waiting for ACK from: "
                f"{', '.join(self.pending_agent_ids)}"
            )

        self.round_number += 1
        self._pending = set(self._participant_ids)
        self._refresh_state()

        return self.round_number

    def acknowledge(self, agent_id: str) -> None:
        """Record the ACK of a participant for the current round."""

        if agent_id not in self._participant_ids:
            raise ValueError(f"Unknown participant: {agent_id}")

        if self.round_number == 0:
            raise RuntimeError("No round has been started.")

        self._pending.discard(agent_id)
        self._refresh_state()

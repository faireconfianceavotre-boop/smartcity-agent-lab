"""
CentralAgent: the global decision-maker of the centralized architecture.

It knows the whole fleet (its TruckAgents) and assigns missions to them
directly, top-down. No ACL negotiation is involved: this is the difference
with the decentralized architecture, where each TruckAgent decides locally
and a CoordinatorAgent only synchronizes.

The decision rule itself (centralized Q-Learning) is not implemented yet.
"""

from __future__ import annotations

from environment import City

from .base_agent import AgentType, BaseAgent
from .truck_agent import TruckAgent


class CentralAgent(BaseAgent):
    """Decides the assignment of the whole fleet."""

    def __init__(self, truck_agents=(), agent_id: str = "Central_Agent"):
        super().__init__(agent_id)

        self.truck_agents: dict[str, TruckAgent] = {}

        for truck_agent in truck_agents:
            self.register_truck_agent(truck_agent)

    @property
    def agent_type(self) -> AgentType:
        return AgentType.CENTRAL

    def register_truck_agent(self, truck_agent: TruckAgent) -> None:
        """Add a TruckAgent to the fleet controlled by this agent."""

        if not isinstance(truck_agent, TruckAgent):
            raise TypeError("truck_agent must be a TruckAgent")

        if truck_agent.agent_id in self.truck_agents:
            raise ValueError(
                f"Truck agent already registered: {truck_agent.agent_id}"
            )

        self.truck_agents[truck_agent.agent_id] = truck_agent

    def _get_truck_agent(self, agent_id: str) -> TruckAgent:
        truck_agent = self.truck_agents.get(agent_id)

        if truck_agent is None:
            raise ValueError(f"Unknown truck agent: {agent_id}")

        return truck_agent

    def available_truck_agents(self) -> list[TruckAgent]:
        """Truck agents that can receive a mission now."""

        return [a for a in self.truck_agents.values() if a.is_available]

    def decide_assignments(self, city: City) -> dict[str, str]:
        """
        Decide {agent_id: zone_id} for the whole fleet.

        To be provided by the centralized Q-Learning policy (Phase 4).
        """

        raise NotImplementedError(
            "No decision rule yet: centralized Q-Learning is not implemented."
        )

    def assign_mission(self, agent_id: str, zone_id: str) -> None:
        """Assign a mission directly to one truck agent."""

        self._get_truck_agent(agent_id).accept_mission(zone_id)

    def dispatch(self, assignments: dict[str, str]) -> None:
        """
        Apply {agent_id: zone_id} to the fleet.

        All assignments are checked first: if one is invalid, none is applied.
        """

        for agent_id in assignments:
            truck_agent = self._get_truck_agent(agent_id)

            if not truck_agent.is_available:
                raise ValueError(f"{agent_id} is not available.")

        for agent_id, zone_id in assignments.items():
            self.assign_mission(agent_id, zone_id)

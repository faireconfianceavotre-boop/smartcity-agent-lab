"""
TruckAgent: the intelligent agent that controls one physical Truck.

The Truck (environment.py) is a physical object: it has a load, a capacity
and a location. The TruckAgent is a different object: it has an identity, a
state, a mission and an inbox, and it holds a reference to "its" Truck.

The agent never changes the Truck's attributes itself. It acts on the Truck
only through the City API (collect_zone / unload_truck), so the environment
remains the single place where the physical state changes.
"""

from __future__ import annotations

import config
from environment import City, Truck

from .base_agent import AgentState, AgentType, BaseAgent


class TruckAgent(BaseAgent):
    """Agent controlling one Truck."""

    def __init__(self, truck: Truck, agent_id: str | None = None):
        if not isinstance(truck, Truck):
            raise TypeError("truck must be an environment.Truck")

        super().__init__(agent_id or f"Agent_{truck.truck_id}")

        self.truck = truck
        self.current_mission: str | None = None   # target zone_id

        self._refresh_state()

    @property
    def agent_type(self) -> AgentType:
        return AgentType.TRUCK

    @property
    def truck_id(self) -> str:
        return self.truck.truck_id

    def _is_busy(self) -> bool:
        """Busy = has a mission, or the physical truck is not at the depot."""

        return (
            self.current_mission is not None
            or self.truck.current_location != config.DEPOT_NAME
        )

    def _refresh_state(self) -> None:
        """Keep the agent state consistent with its mission and its truck."""

        if self.state is AgentState.UNAVAILABLE:
            return

        self.state = AgentState.BUSY if self._is_busy() else AgentState.IDLE

    @property
    def is_available(self) -> bool:
        """True if the agent can receive a new mission."""

        return (
            self.state is not AgentState.UNAVAILABLE
            and not self._is_busy()
        )

    def accept_mission(self, zone_id: str) -> None:
        """
        Take a mission (target zone).

        A truck that already has a mission, or is not at the depot, keeps
        its current situation: a new mission is refused (anti-thrashing).
        The critical-urgency exception is not implemented yet.
        """

        if not self.is_available:
            raise ValueError(
                f"{self.agent_id} cannot accept a new mission "
                f"(busy or unavailable)."
            )

        self.current_mission = zone_id
        self._refresh_state()

    def _check_controls_truck_of(self, city: City) -> None:
        """The agent must act on the very Truck object of this city."""

        if not any(t is self.truck for t in city.trucks):
            raise ValueError(
                f"{self.agent_id} does not control a truck of this city."
            )

    def execute_mission(self, city: City) -> dict:
        """Collect the target zone through the City API."""

        if self.current_mission is None:
            raise ValueError(f"{self.agent_id} has no mission.")

        self._check_controls_truck_of(city)

        result = city.collect_zone(self.truck_id, self.current_mission)

        self.current_mission = None
        self._refresh_state()

        return result

    def unload(self, city: City) -> dict:
        """Return to the depot and unload through the City API."""

        self._check_controls_truck_of(city)

        result = city.unload_truck(self.truck_id)

        self._refresh_state()

        return result

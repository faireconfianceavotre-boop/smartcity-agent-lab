"""
City environment for the Smart City Waste Management project.
All numerical values are provisional simulation assumptions.
"""

from dataclasses import dataclass, field
import random

import config


@dataclass
class Container:
    container_id: str
    zone_id: str
    capacity: float
    fill_level: float
    filling_rate: float

    def update(self):
        """Increase the waste level during one time step."""
        self.fill_level = min(
            self.capacity,
            self.fill_level + self.filling_rate
        )

    @property
    def fill_percentage(self):
        return 100 * self.fill_level / self.capacity

    @property
    def is_full(self):
        return self.fill_level >= self.capacity


@dataclass
class Zone:
    zone_id: str
    containers: list = field(default_factory=list)

    @property
    def total_waste(self):
        return sum(c.fill_level for c in self.containers)


@dataclass
class Truck:
    truck_id: str
    capacity: float
    current_load: float = 0
    current_location: str = config.DEPOT_NAME

    @property
    def available_capacity(self):
        return self.capacity - self.current_load


class City:

    def __init__(self):
        random.seed(config.RANDOM_SEED)

        self.name = config.CITY_NAME
        self.zones = []
        self.trucks = []
        self.depot_waste = 0

        self.time_step = 0

        self._create_zones()
        self._create_trucks()

    def _create_zones(self):
        """Create zones and their containers."""

        for zone_name in config.ZONE_NAMES:

            zone = Zone(zone_id=zone_name)

            for i in range(config.CONTAINERS_PER_ZONE):

                container = Container(
                    container_id=f"{zone_name}_C{i+1}",
                    zone_id=zone_name,
                    capacity=config.CONTAINER_CAPACITY,
                    fill_level=config.INITIAL_FILL_LEVEL,
                    filling_rate=random.randint(
                        config.FILLING_RATE_MIN,
                        config.FILLING_RATE_MAX
                    )
                )

                zone.containers.append(container)

            self.zones.append(zone)

    def _create_trucks(self):
        """Create the collection trucks."""

        for i in range(config.NUM_TRUCKS):

            truck = Truck(
                truck_id=f"Truck_{i+1}",
                capacity=config.TRUCK_CAPACITY
            )

            self.trucks.append(truck)

    def advance_time(self):
        """Advance the simulation by one time step."""

        for zone in self.zones:
            for container in zone.containers:
                container.update()

        self.time_step += 1

    def get_statistics(self):
        """Return basic city statistics."""

        containers = [
            c for zone in self.zones
            for c in zone.containers
        ]

        container_waste = sum(c.fill_level for c in containers)
        truck_waste = sum(t.current_load for t in self.trucks)

        total_waste = (
            container_waste
            + truck_waste
            + self.depot_waste
        )

        return {
            "time_step": self.time_step,
            "zones": len(self.zones),
            "containers": len(containers),
            "trucks": len(self.trucks),
            "container_waste": round(container_waste, 2),
            "truck_waste": round(truck_waste, 2),
            "depot_waste": round(self.depot_waste, 2),
            "total_waste": round(total_waste, 2),
            "average_fill_percentage": round(
                sum(c.fill_percentage for c in containers)
                / len(containers), 2
            ),
            "full_containers": sum(c.is_full for c in containers)
        }

    def collect_zone(self, truck_id, zone_id):
        """
        Collect waste from one zone.
        Containers with the highest fill levels
        are served first.
        If the zone holds no waste, the truck does not move
        and nothing is collected.
        """

        truck = next(
            (t for t in self.trucks if t.truck_id == truck_id),
            None
        )

        zone = next(
            (z for z in self.zones if z.zone_id == zone_id),
            None
        )

        if truck is None:
            raise ValueError(f"Unknown truck: {truck_id}")

        if zone is None:
            raise ValueError(f"Unknown zone: {zone_id}")

        if truck.current_location != config.DEPOT_NAME:
            raise ValueError("Truck must be at the depot before assignment.")

        # Empty zone: no movement, no collection, truck state unchanged
        if zone.total_waste <= 0:
            return {
                "truck": truck.truck_id,
                "zone": zone.zone_id,
                "collected_waste": 0,
                "containers_served": [],
                "truck_load": round(truck.current_load, 2),
                "remaining_capacity": round(
                    truck.available_capacity, 2
                )
            }

        truck.current_location = zone_id

        collected = 0
        collected_containers = []

        # Highest fill level first
        sorted_containers = sorted(
            zone.containers,
            key=lambda c: c.fill_level,
            reverse=True
        )

        for container in sorted_containers:

            available = truck.available_capacity

            if available <= 0:
                break

            amount = min(
                container.fill_level,
                available
            )

            if amount > 0:
                container.fill_level -= amount
                truck.current_load += amount
                collected += amount

                collected_containers.append(
                    container.container_id
                )

        return {
            "truck": truck.truck_id,
            "zone": zone.zone_id,
            "collected_waste": round(collected, 2),
            "containers_served": collected_containers,
            "truck_load": round(truck.current_load, 2),
            "remaining_capacity": round(
                truck.available_capacity, 2
            )
        }

    def unload_truck(self, truck_id):
        """Return a truck to the depot and unload its waste."""

        truck = next(
            (t for t in self.trucks if t.truck_id == truck_id),
            None
        )

        if truck is None:
            raise ValueError(f"Unknown truck: {truck_id}")

        collected_waste = truck.current_load

        # Add unloaded waste to depot inventory
        self.depot_waste += collected_waste

        # Empty the truck
        truck.current_load = 0
        truck.current_location = config.DEPOT_NAME

        return {
            "truck": truck.truck_id,
            "unloaded_waste": round(collected_waste, 2),
            "depot_total_waste": round(self.depot_waste, 2),
            "current_location": truck.current_location
        }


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

        total_waste = sum(c.fill_level for c in containers)

        return {
            "time_step": self.time_step,
            "zones": len(self.zones),
            "containers": len(containers),
            "trucks": len(self.trucks),
            "total_waste": round(total_waste, 2),
            "average_fill_percentage": round(
                sum(c.fill_percentage for c in containers)
                / len(containers), 2
            ),
            "full_containers": sum(c.is_full for c in containers)
        }

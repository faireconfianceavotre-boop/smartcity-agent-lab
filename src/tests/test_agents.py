"""
Tests of the multi-agent layer: instantiation, agent/truck relations and
the separation between CentralAgent and CoordinatorAgent.

Run from the repository root:
    python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import config
from environment import City, Truck
from agents import (
    AgentState,
    AgentType,
    BaseAgent,
    CentralAgent,
    CoordinatorAgent,
    Message,
    Performative,
    TruckAgent,
)


class DummyAgent(BaseAgent):
    """Minimal concrete agent, only used to test BaseAgent."""

    @property
    def agent_type(self):
        return AgentType.COORDINATOR


def make_fleet(city):
    return [TruckAgent(t) for t in city.trucks]


class TestBaseAgent(unittest.TestCase):

    def test_base_agent_is_abstract(self):
        with self.assertRaises(TypeError):
            BaseAgent("A")

    def test_identity_type_and_initial_state(self):
        agent = DummyAgent("A")
        self.assertEqual(agent.agent_id, "A")
        self.assertEqual(agent.agent_type, AgentType.COORDINATOR)
        self.assertEqual(agent.state, AgentState.IDLE)
        self.assertEqual(agent.inbox, [])

    def test_agent_id_must_be_non_empty(self):
        with self.assertRaises(ValueError):
            DummyAgent("")

    def test_send_and_receive(self):
        a, b = DummyAgent("A"), DummyAgent("B")
        sent = a.send(b, Performative.INFORM, {"x": 1})
        self.assertIsInstance(sent, Message)
        self.assertEqual(b.inbox, [sent])
        self.assertEqual(sent.sender_id, "A")
        self.assertEqual(sent.receiver_id, "B")
        self.assertEqual(sent.performative, Performative.INFORM)
        self.assertEqual(sent.content, {"x": 1})
        self.assertEqual(a.inbox, [])

    def test_read_messages_empties_inbox(self):
        a, b = DummyAgent("A"), DummyAgent("B")
        a.send(b, Performative.QUERY)
        self.assertEqual(len(b.read_messages()), 1)
        self.assertEqual(b.inbox, [])

    def test_receive_refuses_message_for_another_agent(self):
        a, b = DummyAgent("A"), DummyAgent("B")
        with self.assertRaises(ValueError):
            a.receive(Message("B", "C", Performative.INFORM))

    def test_send_requires_an_agent_receiver(self):
        with self.assertRaises(TypeError):
            DummyAgent("A").send("B", Performative.INFORM)


class TestInstantiation(unittest.TestCase):

    def test_all_concrete_agents_can_be_created(self):
        city = City()
        truck_agent = TruckAgent(city.trucks[0])
        central = CentralAgent()
        coordinator = CoordinatorAgent()

        self.assertEqual(truck_agent.agent_type, AgentType.TRUCK)
        self.assertEqual(central.agent_type, AgentType.CENTRAL)
        self.assertEqual(coordinator.agent_type, AgentType.COORDINATOR)

        for agent in (truck_agent, central, coordinator):
            self.assertIsInstance(agent, BaseAgent)
            self.assertEqual(agent.state, AgentState.IDLE)

    def test_creating_agents_does_not_change_the_environment(self):
        city = City()
        before = city.get_statistics()

        fleet = make_fleet(city)
        central = CentralAgent(fleet)
        coordinator = CoordinatorAgent()
        for agent in fleet:
            coordinator.register_participant(agent)

        self.assertEqual(city.get_statistics(), before)
        self.assertTrue(
            all(t.current_location == config.DEPOT_NAME for t in city.trucks)
        )


class TestTruckAgent(unittest.TestCase):

    def setUp(self):
        self.city = City()
        self.truck = self.city.trucks[0]
        self.agent = TruckAgent(self.truck)

    def test_agent_controls_the_given_truck_but_is_not_the_truck(self):
        self.assertIs(self.agent.truck, self.truck)
        self.assertEqual(self.agent.truck_id, "Truck_1")
        self.assertNotIsInstance(self.agent, Truck)
        self.assertNotEqual(self.agent.agent_id, self.truck.truck_id)

    def test_one_agent_per_truck(self):
        fleet = make_fleet(self.city)
        self.assertEqual(len(fleet), config.NUM_TRUCKS)
        self.assertEqual(len({a.agent_id for a in fleet}), config.NUM_TRUCKS)
        for agent, truck in zip(fleet, self.city.trucks):
            self.assertIs(agent.truck, truck)

    def test_requires_a_truck(self):
        with self.assertRaises(TypeError):
            TruckAgent("Truck_1")
        with self.assertRaises(TypeError):
            TruckAgent(self.agent)

    def test_mission_lifecycle(self):
        stats_before = self.city.get_statistics()
        self.assertTrue(self.agent.is_available)

        self.agent.accept_mission("Zone_1")
        self.assertEqual(self.agent.current_mission, "Zone_1")
        self.assertEqual(self.agent.state, AgentState.BUSY)
        self.assertFalse(self.agent.is_available)

        result = self.agent.execute_mission(self.city)
        self.assertEqual(result["collected_waste"], 240)
        self.assertEqual(self.truck.current_load, 240)
        self.assertEqual(self.truck.current_location, "Zone_1")
        self.assertIsNone(self.agent.current_mission)
        self.assertEqual(self.agent.state, AgentState.BUSY)

        unloaded = self.agent.unload(self.city)
        self.assertEqual(unloaded["unloaded_waste"], 240)
        self.assertEqual(self.truck.current_location, config.DEPOT_NAME)
        self.assertEqual(self.agent.state, AgentState.IDLE)
        self.assertTrue(self.agent.is_available)

        stats_after = self.city.get_statistics()
        self.assertEqual(stats_after["total_waste"],
                         stats_before["total_waste"])
        self.assertEqual(stats_after["depot_waste"], 240)

    def test_busy_agent_keeps_its_mission(self):
        self.agent.accept_mission("Zone_1")
        with self.assertRaises(ValueError):
            self.agent.accept_mission("Zone_2")
        self.assertEqual(self.agent.current_mission, "Zone_1")

    def test_empty_zone_leaves_truck_at_depot_and_agent_idle(self):
        for container in self.city.zones[0].containers:
            container.fill_level = 0

        self.agent.accept_mission("Zone_1")
        result = self.agent.execute_mission(self.city)

        self.assertEqual(result["collected_waste"], 0)
        self.assertEqual(self.truck.current_location, config.DEPOT_NAME)
        self.assertEqual(self.agent.state, AgentState.IDLE)
        self.assertTrue(self.agent.is_available)

    def test_execute_without_mission_is_refused(self):
        with self.assertRaises(ValueError):
            self.agent.execute_mission(self.city)

    def test_agent_only_acts_on_the_truck_of_its_own_city(self):
        other_city = City()
        before = other_city.get_statistics()

        self.agent.accept_mission("Zone_1")
        with self.assertRaises(ValueError):
            self.agent.execute_mission(other_city)

        self.assertEqual(other_city.get_statistics(), before)

    def test_unavailable_agent_refuses_missions(self):
        self.agent.state = AgentState.UNAVAILABLE
        self.assertFalse(self.agent.is_available)
        with self.assertRaises(ValueError):
            self.agent.accept_mission("Zone_1")


class TestCentralAgent(unittest.TestCase):

    def setUp(self):
        self.city = City()
        self.fleet = make_fleet(self.city)
        self.central = CentralAgent(self.fleet)

    def test_central_agent_knows_the_whole_fleet(self):
        self.assertEqual(
            set(self.central.truck_agents),
            {a.agent_id for a in self.fleet}
        )
        self.assertEqual(len(self.central.available_truck_agents()),
                         config.NUM_TRUCKS)

    def test_registration_rules(self):
        with self.assertRaises(ValueError):
            self.central.register_truck_agent(self.fleet[0])
        with self.assertRaises(TypeError):
            self.central.register_truck_agent(self.city.trucks[0])

    def test_assign_mission_reaches_only_the_target_agent(self):
        self.central.assign_mission("Agent_Truck_1", "Zone_3")
        self.assertEqual(self.fleet[0].current_mission, "Zone_3")
        self.assertTrue(all(a.current_mission is None for a in self.fleet[1:]))
        self.assertEqual(len(self.central.available_truck_agents()),
                         config.NUM_TRUCKS - 1)

    def test_unknown_agent_is_refused(self):
        with self.assertRaises(ValueError):
            self.central.assign_mission("Agent_Truck_99", "Zone_1")

    def test_dispatch_is_all_or_nothing(self):
        with self.assertRaises(ValueError):
            self.central.dispatch({
                "Agent_Truck_1": "Zone_1",
                "Agent_Truck_2": "Zone_2",
                "Agent_Truck_99": "Zone_3",
            })
        self.assertTrue(all(a.current_mission is None for a in self.fleet))

        self.fleet[1].accept_mission("Zone_5")
        with self.assertRaises(ValueError):
            self.central.dispatch({
                "Agent_Truck_1": "Zone_1",
                "Agent_Truck_2": "Zone_2",
            })
        self.assertIsNone(self.fleet[0].current_mission)
        self.assertEqual(self.fleet[1].current_mission, "Zone_5")

    def test_decision_rule_is_not_implemented_yet(self):
        with self.assertRaises(NotImplementedError):
            self.central.decide_assignments(self.city)

    def test_centralized_cycle_conserves_waste(self):
        total_before = self.city.get_statistics()["total_waste"]

        self.central.dispatch({
            f"Agent_Truck_{i + 1}": f"Zone_{i + 1}" for i in range(5)
        })
        for agent in self.fleet[:5]:
            agent.execute_mission(self.city)
        for agent in self.fleet[:5]:
            agent.unload(self.city)

        stats = self.city.get_statistics()
        self.assertEqual(stats["total_waste"], total_before)
        self.assertEqual(stats["depot_waste"], total_before)
        self.assertEqual(stats["container_waste"], 0)
        self.assertEqual(len(self.central.available_truck_agents()),
                         config.NUM_TRUCKS)


class TestCoordinatorAgent(unittest.TestCase):

    def setUp(self):
        self.city = City()
        self.fleet = make_fleet(self.city)
        self.coordinator = CoordinatorAgent()
        for agent in self.fleet:
            self.coordinator.register_participant(agent)

    def test_participants_are_the_truck_agents_ids(self):
        self.assertEqual(
            self.coordinator.participant_ids,
            sorted(a.agent_id for a in self.fleet)
        )

    def test_barrier_waits_for_every_ack(self):
        self.assertFalse(self.coordinator.barrier_reached)
        self.assertEqual(self.coordinator.start_round(), 1)
        self.assertEqual(self.coordinator.state, AgentState.BUSY)
        self.assertFalse(self.coordinator.barrier_reached)

        for agent in self.fleet[:-1]:
            self.coordinator.acknowledge(agent.agent_id)
        self.assertFalse(self.coordinator.barrier_reached)
        self.assertEqual(self.coordinator.pending_agent_ids,
                         [self.fleet[-1].agent_id])

        self.coordinator.acknowledge(self.fleet[-1].agent_id)
        self.assertTrue(self.coordinator.barrier_reached)
        self.assertEqual(self.coordinator.state, AgentState.IDLE)

    def test_next_round_is_refused_before_the_barrier(self):
        self.coordinator.start_round()
        with self.assertRaises(RuntimeError):
            self.coordinator.start_round()

        for agent in self.fleet:
            self.coordinator.acknowledge(agent.agent_id)
        self.assertEqual(self.coordinator.start_round(), 2)

    def test_invalid_acknowledgements(self):
        with self.assertRaises(RuntimeError):
            self.coordinator.acknowledge(self.fleet[0].agent_id)

        self.coordinator.start_round()
        with self.assertRaises(ValueError):
            self.coordinator.acknowledge("Agent_Truck_99")

    def test_coordinator_cannot_register_itself(self):
        with self.assertRaises(ValueError):
            self.coordinator.register_participant(self.coordinator)

    def test_coordinator_has_no_decision_power(self):
        for name in ("assign_mission", "dispatch", "decide_assignments",
                     "accept_mission", "execute_mission", "unload"):
            self.assertFalse(hasattr(CoordinatorAgent, name), name)

        for value in vars(self.coordinator).values():
            self.assertNotIsInstance(value, (TruckAgent, Truck))
            if isinstance(value, (set, list, tuple, dict)):
                for item in value:
                    self.assertNotIsInstance(item, (TruckAgent, Truck))

    def test_a_full_round_does_not_touch_trucks_or_environment(self):
        before = self.city.get_statistics()

        self.coordinator.start_round()
        for agent in self.fleet:
            self.coordinator.acknowledge(agent.agent_id)

        self.assertEqual(self.city.get_statistics(), before)
        self.assertTrue(all(a.current_mission is None for a in self.fleet))
        self.assertTrue(all(a.state == AgentState.IDLE for a in self.fleet))

    def test_truck_agent_can_message_the_coordinator(self):
        sent = self.fleet[0].send(
            self.coordinator, Performative.INFORM, {"event": "mission_done"}
        )
        self.assertEqual(self.coordinator.inbox, [sent])
        self.assertEqual(sent.sender_id, self.fleet[0].agent_id)


if __name__ == "__main__":
    unittest.main()

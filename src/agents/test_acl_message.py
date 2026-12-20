"""
Tests of the FIPA-ACL message structure and of its integration in BaseAgent:
creation, validation, sending, receiving, conversations, and the separation
between the centralized and the decentralized approaches.

The transport is in-memory: these tests do not involve any distributed
communication.

Run from the repository root:
    python -m unittest discover -s tests -v
"""

import dataclasses
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from environment import City
from agents import (
    ACLMessage,
    ACLPerformative,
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


def make_message(**overrides):
    fields = dict(
        performative=ACLPerformative.INFORM,
        sender="A",
        receiver="B",
    )
    fields.update(overrides)
    return ACLMessage(**fields)


class TestACLPerformative(unittest.TestCase):

    def test_exactly_the_nine_project_performatives(self):
        self.assertEqual(
            {p.name for p in ACLPerformative},
            {"INFORM", "REQUEST", "AGREE", "REFUSE", "CFP", "PROPOSE",
             "ACCEPT_PROPOSAL", "REJECT_PROPOSAL", "FAILURE"}
        )

    def test_values_are_the_standard_fipa_names(self):
        self.assertEqual(ACLPerformative.INFORM.value, "inform")
        self.assertEqual(ACLPerformative.CFP.value, "cfp")
        self.assertEqual(ACLPerformative.ACCEPT_PROPOSAL.value,
                         "accept-proposal")
        self.assertEqual(ACLPerformative.REJECT_PROPOSAL.value,
                         "reject-proposal")

    def test_does_not_replace_the_initial_performative_enum(self):
        self.assertIsNot(ACLPerformative, Performative)
        self.assertTrue(hasattr(Performative, "QUERY"))
        self.assertFalse(hasattr(ACLPerformative, "QUERY"))


class TestACLMessageCreation(unittest.TestCase):

    def test_minimal_message_has_empty_optional_fields(self):
        msg = make_message()
        self.assertEqual(msg.performative, ACLPerformative.INFORM)
        self.assertEqual(msg.sender, "A")
        self.assertEqual(msg.receiver, "B")
        for name in ("content", "language", "ontology", "protocol",
                     "conversation_id", "reply_with", "in_reply_to"):
            self.assertIsNone(getattr(msg, name), name)

    def test_message_with_all_fields(self):
        msg = ACLMessage(
            performative=ACLPerformative.CFP,
            sender="A",
            receiver="B",
            content={"zone": "Zone_1"},
            language="python-dict",
            ontology="smart-waste",
            protocol="fipa-contract-net",
            conversation_id="conv-1",
            reply_with="cfp-1",
            in_reply_to="prev-0",
        )
        self.assertEqual(msg.content, {"zone": "Zone_1"})
        self.assertEqual(msg.language, "python-dict")
        self.assertEqual(msg.ontology, "smart-waste")
        self.assertEqual(msg.protocol, "fipa-contract-net")
        self.assertEqual(msg.conversation_id, "conv-1")
        self.assertEqual(msg.reply_with, "cfp-1")
        self.assertEqual(msg.in_reply_to, "prev-0")

    def test_message_is_immutable(self):
        msg = make_message()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            msg.sender = "C"

    def test_content_dict_is_copied(self):
        content = {"zone": "Zone_1"}
        msg = make_message(content=content)
        content["zone"] = "Zone_2"
        self.assertEqual(msg.content, {"zone": "Zone_1"})

    def test_content_accepts_dict_string_or_none(self):
        self.assertEqual(make_message(content="text").content, "text")
        self.assertEqual(make_message(content={}).content, {})
        self.assertIsNone(make_message(content=None).content)

    def test_equal_messages_compare_equal(self):
        self.assertEqual(make_message(content={"a": 1}),
                         make_message(content={"a": 1}))
        self.assertNotEqual(make_message(),
                            make_message(performative=ACLPerformative.REQUEST))


class TestACLMessageValidation(unittest.TestCase):

    def test_performative_must_be_an_acl_performative(self):
        for bad in ("inform", None, Performative.INFORM, 1):
            with self.assertRaises(TypeError, msg=repr(bad)):
                make_message(performative=bad)

    def test_sender_and_receiver_must_be_non_empty_strings(self):
        for name in ("sender", "receiver"):
            with self.assertRaises(ValueError, msg=name):
                make_message(**{name: ""})
            for bad in (None, 3):
                with self.assertRaises(TypeError, msg=f"{name}={bad!r}"):
                    make_message(**{name: bad})

    def test_content_type_is_validated(self):
        for bad in ([1, 2], 3, ("a",), 1.5):
            with self.assertRaises(TypeError, msg=repr(bad)):
                make_message(content=bad)

    def test_optional_fields_are_none_or_non_empty_strings(self):
        for name in ("language", "ontology", "protocol",
                     "conversation_id", "reply_with", "in_reply_to"):
            with self.assertRaises(ValueError, msg=name):
                make_message(**{name: ""})
            with self.assertRaises(TypeError, msg=name):
                make_message(**{name: 5})


class TestACLMessageReply(unittest.TestCase):

    def setUp(self):
        self.cfp = ACLMessage(
            performative=ACLPerformative.CFP,
            sender="A",
            receiver="B",
            content={"zone": "Zone_1"},
            language="python-dict",
            ontology="smart-waste",
            protocol="fipa-contract-net",
            conversation_id="conv-1",
            reply_with="cfp-1",
        )

    def test_reply_goes_back_and_keeps_the_conversation(self):
        reply = self.cfp.create_reply(
            ACLPerformative.PROPOSE, {"cost": 12}, reply_with="prop-1"
        )
        self.assertEqual(reply.performative, ACLPerformative.PROPOSE)
        self.assertEqual(reply.sender, "B")
        self.assertEqual(reply.receiver, "A")
        self.assertEqual(reply.content, {"cost": 12})
        self.assertEqual(reply.conversation_id, "conv-1")
        self.assertEqual(reply.protocol, "fipa-contract-net")
        self.assertEqual(reply.ontology, "smart-waste")
        self.assertEqual(reply.language, "python-dict")
        self.assertEqual(reply.in_reply_to, "cfp-1")
        self.assertEqual(reply.reply_with, "prop-1")

    def test_reply_without_reply_with_in_the_original(self):
        reply = make_message().create_reply(ACLPerformative.AGREE)
        self.assertIsNone(reply.in_reply_to)
        self.assertIsNone(reply.reply_with)

    def test_reply_is_validated_too(self):
        with self.assertRaises(TypeError):
            self.cfp.create_reply("propose")


class TestSendAndReceive(unittest.TestCase):

    def setUp(self):
        self.a = DummyAgent("A")
        self.b = DummyAgent("B")

    def test_new_agents_have_an_empty_acl_inbox(self):
        self.assertEqual(self.a.acl_inbox, [])

    def test_send_message_delivers_the_same_object(self):
        msg = make_message(content={"x": 1})
        returned = self.a.send_message(self.b, msg)
        self.assertIs(returned, msg)
        self.assertEqual(len(self.b.acl_inbox), 1)
        self.assertIs(self.b.acl_inbox[0], msg)
        self.assertEqual(self.a.acl_inbox, [])

    def test_receive_message_stores_a_message_for_this_agent(self):
        msg = make_message()
        self.b.receive_message(msg)
        self.assertEqual(self.b.acl_inbox, [msg])

    def test_receive_refuses_a_message_for_another_agent(self):
        with self.assertRaises(ValueError):
            self.b.receive_message(make_message(receiver="C"))
        self.assertEqual(self.b.acl_inbox, [])

    def test_receive_refuses_non_acl_objects(self):
        for bad in (Message("A", "B", Performative.INFORM), "inform", None):
            with self.assertRaises(TypeError, msg=repr(bad)):
                self.b.receive_message(bad)

    def test_send_requires_an_acl_message_and_an_agent(self):
        with self.assertRaises(TypeError):
            self.a.send_message(self.b, "inform")
        with self.assertRaises(TypeError):
            self.a.send_message(
                self.b, Message("A", "B", Performative.INFORM)
            )
        with self.assertRaises(TypeError):
            self.a.send_message("B", make_message())

    def test_sender_cannot_be_spoofed(self):
        with self.assertRaises(ValueError):
            self.a.send_message(self.b, make_message(sender="C"))
        self.assertEqual(self.b.acl_inbox, [])

    def test_message_must_be_addressed_to_the_given_receiver(self):
        with self.assertRaises(ValueError):
            self.a.send_message(self.b, make_message(receiver="C"))
        self.assertEqual(self.b.acl_inbox, [])

    def test_read_acl_messages_returns_in_order_and_empties(self):
        first = make_message(content="1")
        second = make_message(performative=ACLPerformative.REQUEST,
                              content="2")
        self.a.send_message(self.b, first)
        self.a.send_message(self.b, second)

        self.assertEqual(self.b.read_acl_messages(), [first, second])
        self.assertEqual(self.b.acl_inbox, [])
        self.assertEqual(self.b.read_acl_messages(), [])

    def test_every_performative_can_be_delivered(self):
        for performative in ACLPerformative:
            self.a.send_message(
                self.b, make_message(performative=performative)
            )
        self.assertEqual(
            [m.performative for m in self.b.acl_inbox],
            list(ACLPerformative)
        )

    def test_two_channels_are_independent(self):
        self.a.send_message(self.b, make_message())
        self.assertEqual(self.b.inbox, [])

        self.a.send(self.b, Performative.INFORM, {"x": 1})
        self.assertEqual(len(self.b.inbox), 1)
        self.assertEqual(len(self.b.acl_inbox), 1)

        self.assertEqual(len(self.b.read_messages()), 1)
        self.assertEqual(len(self.b.acl_inbox), 1)
        self.assertEqual(len(self.b.read_acl_messages()), 1)


class TestConversations(unittest.TestCase):

    def test_contract_net_style_exchange_between_two_agents(self):
        a, b = DummyAgent("A"), DummyAgent("B")

        cfp = make_message(
            performative=ACLPerformative.CFP,
            content={"zone": "Zone_1"},
            protocol="fipa-contract-net",
            conversation_id="conv-1",
            reply_with="cfp-1",
        )
        a.send_message(b, cfp)

        received_cfp = b.read_acl_messages()[0]
        proposal = received_cfp.create_reply(
            ACLPerformative.PROPOSE, {"cost": 7}, reply_with="prop-1"
        )
        b.send_message(a, proposal)

        received_proposal = a.read_acl_messages()[0]
        accept = received_proposal.create_reply(
            ACLPerformative.ACCEPT_PROPOSAL
        )
        a.send_message(b, accept)

        final = b.read_acl_messages()[0]
        self.assertEqual(final.performative,
                         ACLPerformative.ACCEPT_PROPOSAL)
        self.assertEqual(final.in_reply_to, "prop-1")
        self.assertEqual(
            {cfp.conversation_id, proposal.conversation_id,
             final.conversation_id},
            {"conv-1"}
        )

    def test_request_can_be_answered_by_refuse_or_failure(self):
        for answer in (ACLPerformative.REFUSE, ACLPerformative.FAILURE):
            a, b = DummyAgent("A"), DummyAgent("B")
            request = make_message(performative=ACLPerformative.REQUEST,
                                   reply_with="req-1")
            a.send_message(b, request)

            reply = b.read_acl_messages()[0].create_reply(answer)
            b.send_message(a, reply)

            received = a.read_acl_messages()[0]
            self.assertEqual(received.performative, answer)
            self.assertEqual(received.in_reply_to, "req-1")


class TestAgentsAndArchitectures(unittest.TestCase):

    def setUp(self):
        self.city = City()
        self.fleet = [TruckAgent(t) for t in self.city.trucks]
        self.coordinator = CoordinatorAgent()
        for agent in self.fleet:
            self.coordinator.register_participant(agent)

    def test_concrete_agents_inherit_acl_communication(self):
        central = CentralAgent(self.fleet)
        for agent in (self.fleet[0], central, self.coordinator):
            self.assertEqual(agent.acl_inbox, [])
            self.assertTrue(callable(agent.send_message))
            self.assertTrue(callable(agent.receive_message))

    def test_truck_agent_informs_the_coordinator(self):
        truck_agent = self.fleet[0]
        msg = ACLMessage(
            performative=ACLPerformative.INFORM,
            sender=truck_agent.agent_id,
            receiver=self.coordinator.agent_id,
            content={"event": "mission_done"},
        )
        truck_agent.send_message(self.coordinator, msg)

        self.assertEqual(self.coordinator.acl_inbox, [msg])

    def test_messages_do_not_make_the_coordinator_decide_or_move_trucks(self):
        stats_before = self.city.get_statistics()

        for agent in self.fleet:
            agent.send_message(self.coordinator, ACLMessage(
                performative=ACLPerformative.REQUEST,
                sender=agent.agent_id,
                receiver=self.coordinator.agent_id,
                content={"event": "ready"},
            ))

        self.assertEqual(len(self.coordinator.acl_inbox), len(self.fleet))
        self.assertTrue(all(a.current_mission is None for a in self.fleet))
        self.assertEqual(self.city.get_statistics(), stats_before)

    def test_truck_agents_can_talk_to_each_other(self):
        a, b = self.fleet[0], self.fleet[1]
        a.send_message(b, ACLMessage(
            performative=ACLPerformative.CFP,
            sender=a.agent_id,
            receiver=b.agent_id,
            content={"zone": "Zone_1"},
        ))
        self.assertEqual(len(b.acl_inbox), 1)
        self.assertEqual(a.acl_inbox, [])

    def test_centralized_dispatch_uses_no_acl_message(self):
        central = CentralAgent(self.fleet)
        central.dispatch({
            "Agent_Truck_1": "Zone_1",
            "Agent_Truck_2": "Zone_2",
        })

        everybody = self.fleet + [central, self.coordinator]
        self.assertTrue(all(a.acl_inbox == [] for a in everybody))
        self.assertTrue(all(a.inbox == [] for a in everybody))
        self.assertEqual(self.fleet[0].current_mission, "Zone_1")

    def test_barrier_ack_is_still_a_direct_call(self):
        self.coordinator.start_round()
        for agent in self.fleet:
            self.coordinator.acknowledge(agent.agent_id)

        self.assertTrue(self.coordinator.barrier_reached)
        self.assertTrue(all(a.acl_inbox == [] for a in self.fleet))
        self.assertEqual(self.coordinator.acl_inbox, [])


if __name__ == "__main__":
    unittest.main()

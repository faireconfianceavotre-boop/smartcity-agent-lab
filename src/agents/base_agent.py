"""
Base building blocks of the multi-agent layer (SMA).

This module defines:
- the vocabulary shared by all agents (type, state, ACL performatives),
- the Message structure exchanged between agents,
- the abstract BaseAgent class.

Communication is in-memory: an agent delivers a message directly into the
inbox of the receiving agent. There is no distributed transport (SPADE/XMPP)
at this stage.

Two channels coexist:
- FIPA-ACL: send_message() / receive_message() exchange ACLMessage objects
  (see acl_message.py); they are stored in acl_inbox.
- Initial lightweight format: send() / receive() exchange Message objects
  stored in inbox. It is kept unchanged for compatibility.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum

from .acl_message import ACLMessage


class AgentType(Enum):
    """Kind of agent."""

    TRUCK = "truck"
    CENTRAL = "central"
    COORDINATOR = "coordinator"


class AgentState(Enum):
    """Generic state of an agent."""

    IDLE = "idle"                  # available
    BUSY = "busy"                  # on a mission / waiting
    UNAVAILABLE = "unavailable"    # breakdown, maintenance


class Performative(Enum):
    """FIPA-ACL performatives listed in docs/architecture (section 4)."""

    INFORM = "inform"
    QUERY = "query"
    PROPOSE = "propose"
    AGREE = "agree"
    REFUSE = "refuse"
    COMMIT = "commit"


@dataclass(frozen=True)
class Message:
    """A message exchanged between two agents."""

    sender_id: str
    receiver_id: str
    performative: Performative
    content: dict = field(default_factory=dict)


class BaseAgent(ABC):
    """
    Abstract base class of all agents.

    An agent has an identifier, a type (fixed by its class), a state and an
    inbox. It is not a physical object of the environment.
    """

    def __init__(self, agent_id: str):
        if not isinstance(agent_id, str) or not agent_id:
            raise ValueError("agent_id must be a non-empty string")

        self.agent_id = agent_id
        self.state = AgentState.IDLE
        self.inbox: list[Message] = []
        self.acl_inbox: list[ACLMessage] = []

    @property
    @abstractmethod
    def agent_type(self) -> AgentType:
        """Type of the agent, defined by each concrete class."""

    def send(self, receiver: BaseAgent, performative: Performative,
             content: dict | None = None) -> Message:
        """Build a message and deliver it to the receiver's inbox."""

        if not isinstance(receiver, BaseAgent):
            raise TypeError("receiver must be a BaseAgent")

        message = Message(
            sender_id=self.agent_id,
            receiver_id=receiver.agent_id,
            performative=performative,
            content=dict(content or {})
        )
        receiver.receive(message)

        return message

    def receive(self, message: Message) -> None:
        """Store a message addressed to this agent."""

        if message.receiver_id != self.agent_id:
            raise ValueError(
                f"Message addressed to {message.receiver_id}, "
                f"not to {self.agent_id}"
            )

        self.inbox.append(message)

    def read_messages(self) -> list[Message]:
        """Return all received messages and empty the inbox."""

        messages, self.inbox = self.inbox, []

        return messages

    def send_message(self, receiver: BaseAgent,
                     message: ACLMessage) -> ACLMessage:
        """
        Deliver an ACLMessage to the receiver's ACL inbox (in-memory).

        The sender of the message must be this agent and its receiver must
        be the given agent.
        """

        if not isinstance(message, ACLMessage):
            raise TypeError("message must be an ACLMessage")

        if not isinstance(receiver, BaseAgent):
            raise TypeError("receiver must be a BaseAgent")

        if message.sender != self.agent_id:
            raise ValueError(
                f"Message sender is {message.sender}, "
                f"not {self.agent_id}"
            )

        if message.receiver != receiver.agent_id:
            raise ValueError(
                f"Message addressed to {message.receiver}, "
                f"not to {receiver.agent_id}"
            )

        receiver.receive_message(message)

        return message

    def receive_message(self, message: ACLMessage) -> None:
        """Store an ACLMessage addressed to this agent."""

        if not isinstance(message, ACLMessage):
            raise TypeError("message must be an ACLMessage")

        if message.receiver != self.agent_id:
            raise ValueError(
                f"Message addressed to {message.receiver}, "
                f"not to {self.agent_id}"
            )

        self.acl_inbox.append(message)

    def read_acl_messages(self) -> list[ACLMessage]:
        """Return all received ACL messages and empty the ACL inbox."""

        messages, self.acl_inbox = self.acl_inbox, []

        return messages

    def __repr__(self):
        return (
            f"{type(self).__name__}(agent_id={self.agent_id!r}, "
            f"state={self.state.value})"
        )

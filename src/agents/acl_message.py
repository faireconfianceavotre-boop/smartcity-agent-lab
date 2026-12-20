"""
FIPA-ACL message structure for the multi-agent layer.

This module defines the performatives used by the project and the ACLMessage
class, which carries the standard FIPA-ACL parameters.

Scope of this step: message structure and validation only. There is no
protocol logic here (no FSM, no Contract Net or Request handlers), and the
transport is the in-memory delivery implemented in BaseAgent. No distributed
communication (SPADE/XMPP) exists at this stage.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ACLPerformative(Enum):
    """
    FIPA-ACL communicative acts used by the project.

    The values are the standard FIPA names.
    """

    INFORM = "inform"
    REQUEST = "request"
    AGREE = "agree"
    REFUSE = "refuse"
    CFP = "cfp"
    PROPOSE = "propose"
    ACCEPT_PROPOSAL = "accept-proposal"
    REJECT_PROPOSAL = "reject-proposal"
    FAILURE = "failure"


# Optional FIPA-ACL parameters: None, or a non-empty string.
_OPTIONAL_FIELDS = (
    "language",
    "ontology",
    "protocol",
    "conversation_id",
    "reply_with",
    "in_reply_to",
)


@dataclass(frozen=True)
class ACLMessage:
    """
    A FIPA-ACL message.

    sender and receiver are agent identifiers (agent_id). A message has a
    single receiver. The content is a dict, a string, or None; a dict is
    shallow-copied so that later changes to the original do not alter the
    message.

    The message is immutable and validated when created.
    """

    performative: ACLPerformative
    sender: str
    receiver: str
    content: dict | str | None = None
    language: str | None = None
    ontology: str | None = None
    protocol: str | None = None
    conversation_id: str | None = None
    reply_with: str | None = None
    in_reply_to: str | None = None

    def __post_init__(self):
        if not isinstance(self.performative, ACLPerformative):
            raise TypeError("performative must be an ACLPerformative")

        for name in ("sender", "receiver"):
            value = getattr(self, name)

            if not isinstance(value, str):
                raise TypeError(f"{name} must be a string")

            if not value:
                raise ValueError(f"{name} must be a non-empty string")

        if self.content is not None and not isinstance(
            self.content, (dict, str)
        ):
            raise TypeError("content must be a dict, a string or None")

        if isinstance(self.content, dict):
            object.__setattr__(self, "content", dict(self.content))

        for name in _OPTIONAL_FIELDS:
            value = getattr(self, name)

            if value is None:
                continue

            if not isinstance(value, str):
                raise TypeError(f"{name} must be a string or None")

            if not value:
                raise ValueError(f"{name} must not be an empty string")

    def create_reply(
        self,
        performative: ACLPerformative,
        content: dict | str | None = None,
        reply_with: str | None = None,
    ) -> ACLMessage:
        """
        Build the reply to this message.

        The reply goes back to the sender, keeps the conversation_id,
        protocol, ontology and language, and its in_reply_to is the
        reply_with of this message.
        """

        return ACLMessage(
            performative=performative,
            sender=self.receiver,
            receiver=self.sender,
            content=content,
            language=self.language,
            ontology=self.ontology,
            protocol=self.protocol,
            conversation_id=self.conversation_id,
            reply_with=reply_with,
            in_reply_to=self.reply_with,
        )

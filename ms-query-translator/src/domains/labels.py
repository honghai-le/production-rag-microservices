from __future__ import annotations

from enum import StrEnum


class QueryLabel(StrEnum):
    """Fixed label set. ms-routing maps each label to a scenario.

    Change it together with ms-routing's policy file and protos/rag/query_translator/v1.
    """

    KNOWLEDGE_QUESTION = "knowledge_question"  # answerable from the knowledge base or the FAQ
    ABOUT_ATTACHMENT = "about_attachment"  # about a file the user attached
    CHITCHAT = "chitchat"  # greeting or small talk
    OUT_OF_SCOPE = "out_of_scope"  # outside the assistant's scope (config/scope.yaml)
    UNCLEAR = "unclear"  # the translator cannot tell what the user wants
    NEEDS_HUMAN = "needs_human"  # the user asks for a person, or only a person can act on it


class ReasoningHint(StrEnum):
    """Why a query needs ms-routing's reasoning tier. Any hint sets needs_reasoning."""

    AMBIGUOUS = "ambiguous"  # it can reasonably mean two different things
    MULTIPLE_INTENTS = "multiple_intents"  # two requests the translator could not split cleanly
    BORDERLINE_SCOPE = "borderline_scope"  # near the edge of the scope or of a refused topic
    SENSITIVE_TOPIC = "sensitive_topic"  # complaint, dispute, possible incident, safety, legal, distress
    DEPENDS_ON_HISTORY = "depends_on_history"  # its meaning hangs on earlier turns not fully resolved

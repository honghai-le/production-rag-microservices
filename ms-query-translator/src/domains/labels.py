from __future__ import annotations

from enum import StrEnum


class QueryLabel(StrEnum):
    """Fixed label set. ms-routing maps each label to a scenario.

    Change it together with ms-routing's policy file and protos/rag/query_translator/v1.
    """

    KNOWLEDGE_QUESTION = "knowledge_question"  # answerable from the knowledge base
    ABOUT_ATTACHMENT = "about_attachment"  # about a file the user attached
    CHITCHAT = "chitchat"  # greeting or small talk
    OUT_OF_SCOPE = "out_of_scope"  # outside what the bot should answer
    UNCLEAR = "unclear"  # needs a clarifying question
    NEEDS_HUMAN = "needs_human"  # the user asks for a person, or the topic requires one

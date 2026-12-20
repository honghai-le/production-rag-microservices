from __future__ import annotations

from enum import StrEnum


class QueryLabel(StrEnum):
    """The labels of ms-query-translator, so the policy's label_actions apply to both planning paths.

    Change it together with config/policy.yaml, ms-query-translator and protos/rag/query_translator/v1.
    """

    KNOWLEDGE_QUESTION = "knowledge_question"  # answerable from the knowledge base or the FAQ
    ABOUT_ATTACHMENT = "about_attachment"  # about a file the user attached
    CHITCHAT = "chitchat"  # greeting or small talk
    OUT_OF_SCOPE = "out_of_scope"  # outside the assistant's scope (config/scope.yaml)
    UNCLEAR = "unclear"  # the model cannot tell what the user wants
    NEEDS_HUMAN = "needs_human"  # the user asks for a person, or only a person can act on it


# The label of the one part a turn has when no model labelled it (stopped, held or degraded).
UNLABELLED = ""

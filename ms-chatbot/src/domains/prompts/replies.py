"""Fixed replies, sent without a model call. ms-routing returns labels only; the words are here.

TODO: one set per language (SimpleQuery.language), reviewed like the FAQ answers.
"""

REFUSAL_TEXT = "I can't help with that request."
OUT_OF_SCOPE_TEXT = (
    "That's outside what I can help with. I can answer questions about our product: plans and pricing, "
    "billing, your account, how features work, and support."
)
CLARIFY_TEXT = "Could you tell me a bit more, for example which plan, invoice or feature you mean?"
CHITCHAT_TEXT = "Hello! Ask me anything about our product, your plan or your account."
STOPPED_TEXT = "I can't help with this topic right now. A person from our team can."
NOT_ENOUGH_EVIDENCE_TEXT = (
    "I couldn't find this in the documents I can use. Could you add details, or shall I connect you to a person?"
)
HANDOFF_TEXT = "I've passed this to our team, and a person will follow up with you here."
HELD_TEXT = "This needs a person from our team, so I've passed your whole message on. They will follow up here."
ROUTING_UNAVAILABLE_TEXT = (
    "I can't answer right now, so I've passed your message to our team. A person will follow up here."
)
CANCELLED_TEXT = "Stopped."

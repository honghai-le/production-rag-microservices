"""YAML text -> domain objects. Every rule here also runs in CI on config/, so a bad file never ships."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

import yaml

from src.applications.errors import InvalidConfigError
from src.domains import OTHER_TOPIC, FaqCatalog, FaqEntry, Scope, Topic


def _document(text: str, name: str) -> dict[str, Any]:
    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise InvalidConfigError(f"The {name} is not valid YAML.", cause=exc) from exc
    if not isinstance(document, dict) or not document.get("version"):
        raise InvalidConfigError(f"The {name} must be a mapping with a version.")
    return document


def _topics(items: Any) -> tuple[Topic, ...]:
    return tuple(
        Topic(
            topic_id=str(item["id"]),
            description=str(item["description"]).strip(),
            examples=tuple(str(e) for e in item.get("examples", ())),
        )
        for item in items or ()
    )


def parse_scope(text: str) -> Scope:
    document = _document(text, "scope")
    try:
        topics = document["topics"]
        scope = Scope(
            version=str(document["version"]),
            purpose=str(document["purpose"]).strip(),
            covered=_topics(topics["covered"]),
            refused=_topics(topics.get("refused")),
        )
    except (KeyError, TypeError) as exc:
        raise InvalidConfigError("The scope is missing a required field.", cause=exc) from exc
    ids = scope.topic_ids()
    if not scope.covered:
        raise InvalidConfigError("The scope covers no topic.")
    if len(set(ids)) != len(ids):
        raise InvalidConfigError("Topic ids must be unique.", detail={"topic_ids": ids})
    if OTHER_TOPIC in ids[:-1]:
        raise InvalidConfigError(f'"{OTHER_TOPIC}" is reserved and cannot be a topic id.')
    return scope


def parse_faq(text: str) -> FaqCatalog:
    document = _document(text, "FAQ")
    entries: list[FaqEntry] = []
    try:
        for item in document.get("entries") or ():
            entries.append(
                FaqEntry(
                    entry_id=str(uuid.UUID(str(item["id"]))),
                    topic=str(item["topic"]),
                    question=str(item["question"]).strip(),
                    alternates=tuple(str(a).strip() for a in item.get("alternates", ())),
                    valid_until=date.fromisoformat(str(item["valid_until"])),
                )
            )
    except (KeyError, TypeError, ValueError) as exc:
        raise InvalidConfigError("An FAQ entry is invalid.", cause=exc) from exc
    ids = [entry.entry_id for entry in entries]
    if len(set(ids)) != len(ids):
        raise InvalidConfigError("FAQ ids must be unique.")
    return FaqCatalog(version=str(document["version"]), entries=tuple(entries))

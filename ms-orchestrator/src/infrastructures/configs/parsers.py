"""YAML text -> domain objects. Every rule here also runs in CI on the files, so a bad one never ships."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date
from typing import Any

import yaml

from src.applications.errors import InvalidConfigError
from src.domains import (
    AGENT_PLANNER_FLAG,
    OTHER_TOPIC,
    Action,
    EmergencyStop,
    FaqCatalog,
    FaqEntry,
    FeatureFlags,
    HandoffRules,
    Policy,
    Priority,
    QueryLabel,
    Scope,
    SignalType,
    Topic,
)


def _document(text: str, name: str) -> dict[str, Any]:
    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise InvalidConfigError(f"The {name} is not valid YAML.", cause=exc) from exc
    if not isinstance(document, dict) or not document.get("version"):
        raise InvalidConfigError(f"The {name} must be a mapping with a version.")
    return document


def _strings(value: Any) -> tuple[str, ...]:
    return tuple(str(item) for item in value or ())


def parse_policy(text: str) -> Policy:
    document = _document(text, "routing policy")
    try:
        stop = document.get("emergency_stop") or {}
        handoff = document["handoff"]
        signals = frozenset(SignalType(s) for s in handoff["signals"])
        policy = Policy(
            version=str(document["version"]),
            emergency_stop=EmergencyStop(
                topics=frozenset(_strings(stop.get("topics"))),
                labels=frozenset(_strings(stop.get("labels"))),
                keywords=_strings(stop.get("keywords")),
            ),
            handoff=HandoffRules(
                labels=frozenset(_strings(handoff.get("labels"))),
                keywords={
                    str(reason): _strings(phrases) for reason, phrases in (handoff.get("keywords") or {}).items()
                },
                signals=signals,
                exclusive_signals=frozenset(SignalType(s) for s in handoff.get("exclusive_signals") or ()),
                priorities={str(reason): Priority(p) for reason, p in (handoff.get("priorities") or {}).items()},
                queues={str(topic): str(queue) for topic, queue in (handoff.get("queues") or {}).items()},
                default_queue=str(handoff["default_queue"]),
                clarify_limit=int(handoff.get("clarify_limit", 2)),
            ),
            label_actions={str(label): Action(action) for label, action in document["label_actions"].items()},
            review_keywords=_strings(document.get("review_keywords")),
            max_search_queries=int(document.get("max_search_queries", 4)),
        )
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise InvalidConfigError("The routing policy is missing a field or has an unknown value.", cause=exc) from exc
    if set(policy.label_actions) != {label.value for label in QueryLabel}:
        raise InvalidConfigError("label_actions must give an action for every label, and only for those.")
    if Action.STOPPED in policy.label_actions.values():
        raise InvalidConfigError("Only the emergency stop sets stopped; no label may map to it.")
    if not policy.handoff.exclusive_signals <= signals:
        raise InvalidConfigError("Every exclusive signal must also be a handoff signal.")
    if policy.max_search_queries < 1 or policy.handoff.clarify_limit < 0:
        raise InvalidConfigError("max_search_queries must be at least 1 and clarify_limit at least 0.")
    return policy


def _topics(items: Any) -> tuple[Topic, ...]:
    return tuple(
        Topic(
            topic_id=str(item["id"]),
            description=str(item["description"]).strip(),
            examples=_strings(item.get("examples")),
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
    ids = [t.topic_id for t in (*scope.covered, *scope.refused)]
    if not scope.covered or len(set(ids)) != len(ids) or OTHER_TOPIC in ids:
        raise InvalidConfigError("The scope needs covered topics with unique ids, and none named other.")
    return scope


def parse_faq(text: str) -> FaqCatalog:
    """Same rules as ms-query-translator's: the model sees the questions only, never the answers."""
    document = _document(text, "FAQ")
    entries: list[FaqEntry] = []
    try:
        for item in document.get("entries") or ():
            entries.append(
                FaqEntry(
                    entry_id=str(uuid.UUID(str(item["id"]))),
                    topic=str(item["topic"]),
                    question=str(item["question"]).strip(),
                    alternates=_strings(item.get("alternates")),
                    valid_until=date.fromisoformat(str(item["valid_until"])),
                )
            )
    except (KeyError, TypeError, ValueError) as exc:
        raise InvalidConfigError("An FAQ entry is invalid.", cause=exc) from exc
    ids = [entry.entry_id for entry in entries]
    if len(set(ids)) != len(ids):
        raise InvalidConfigError("FAQ ids must be unique.")
    return FaqCatalog(version=str(document["version"]), entries=tuple(entries))


def parse_feature_flags(text: str) -> FeatureFlags:
    """What AppConfig Data returns for a feature-flag profile: {"<flag>": {"enabled": true, ...}, ...}.

    Not YAML and without a version field, unlike the other documents: the version is a hash of the
    text. A flag that is missing, or not a boolean, is left unset, so the default applies.
    """
    try:
        document = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InvalidConfigError("The feature flags are not valid JSON.", cause=exc) from exc
    if not isinstance(document, dict):
        raise InvalidConfigError("The feature flags must be a mapping of flag names.")
    flag = document.get(AGENT_PLANNER_FLAG)
    enabled = flag.get("enabled") if isinstance(flag, dict) else None
    return FeatureFlags(
        version=hashlib.sha256(text.encode("utf-8")).hexdigest()[:12],
        agent_planner=enabled if isinstance(enabled, bool) else None,
    )

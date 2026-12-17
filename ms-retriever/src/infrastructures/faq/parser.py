"""config/faq.yaml -> FaqCatalog, answers and audiences included. The same checks run in CI."""

from __future__ import annotations

import uuid
from datetime import date

import yaml

from src.applications.errors import InvalidConfigError
from src.domains import FaqCatalog, FaqEntry


def parse_faq(text: str) -> FaqCatalog:
    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise InvalidConfigError("The FAQ is not valid YAML.", cause=exc) from exc
    if not isinstance(document, dict) or not document.get("version"):
        raise InvalidConfigError("The FAQ must be a mapping with a version.")
    entries: list[FaqEntry] = []
    try:
        for item in document.get("entries") or ():
            entries.append(
                FaqEntry(
                    entry_id=str(uuid.UUID(str(item["id"]))),
                    topic=str(item["topic"]),
                    question=str(item["question"]).strip(),
                    answer=" ".join(str(item["answer"]).split()),
                    audiences=tuple(str(a) for a in item.get("audiences") or ()),
                    valid_until=date.fromisoformat(str(item["valid_until"])),
                )
            )
    except (KeyError, TypeError, ValueError) as exc:
        raise InvalidConfigError("An FAQ entry is invalid.", cause=exc) from exc
    ids = [entry.entry_id for entry in entries]
    if len(set(ids)) != len(ids):
        raise InvalidConfigError("FAQ ids must be unique.")
    if any(not entry.answer for entry in entries):
        raise InvalidConfigError("Every FAQ entry needs an answer.")
    return FaqCatalog(version=str(document["version"]), entries=tuple(entries))

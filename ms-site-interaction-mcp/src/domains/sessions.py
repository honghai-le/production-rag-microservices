"""Lifetime of a browser session: an idle timeout, an absolute cap and a number per user. No I/O here."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from urllib.parse import urlsplit

from .models import BackendSession, BrowserSession


@dataclass(frozen=True)
class SessionLimits:
    idle_seconds: int  # closed after this long without a tool call
    max_seconds: int  # closed this long after it opened, whatever happens
    per_user: int  # open browsers a user may have at once


def new_session(
    handle: str, owner: str, backend: BackendSession, *, now: datetime, limits: SessionLimits
) -> BrowserSession:
    return BrowserSession(
        handle=handle,
        owner=owner,
        backend=backend,
        created_at=now,
        last_activity=now,
        expires_at=now + timedelta(seconds=limits.max_seconds),
    )


def is_expired(session: BrowserSession, *, now: datetime, limits: SessionLimits) -> bool:
    return now >= session.expires_at or now - session.last_activity >= timedelta(seconds=limits.idle_seconds)


def ends_at(session: BrowserSession, *, limits: SessionLimits) -> datetime:
    """When the record may be deleted: at the idle timeout or the cap, whichever comes first (the store's TTL)."""
    return min(session.expires_at, session.last_activity + timedelta(seconds=limits.idle_seconds))


def touched(session: BrowserSession, *, now: datetime) -> BrowserSession:
    return replace(session, last_activity=now)


def same_page(first: str | None, second: str | None) -> bool:
    """True when two URLs name the same page: the fragment (#...) is ignored."""
    if first is None or second is None:
        return False
    return urlsplit(first)._replace(fragment="") == urlsplit(second)._replace(fragment="")

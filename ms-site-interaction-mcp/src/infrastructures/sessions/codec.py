"""BrowserSession <-> a flat record (DynamoDB item or a dict in memory)."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from src.domains import BackendSession, BrowserSession, DialogAction, ElementRef, PendingDialog, SessionLimits, ends_at

# Extra time before the record may be deleted, so a call that is just ending still finds it.
TTL_GRACE_SECONDS = 300


def to_record(session: BrowserSession, *, limits: SessionLimits) -> dict[str, Any]:
    state = {
        "refs": [[r.ref, r.role, r.name, r.nth, r.text] for r in session.refs.values()],
        "refs_url": session.refs_url,
        "dialog": [session.pending_dialog.action.value, session.pending_dialog.prompt_text],
        "console": list(session.console),
        "network": list(session.network),
    }
    return {
        "owner": session.owner,
        "handle": session.handle,
        "backend": session.backend.backend,
        "session_id": session.backend.session_id,
        "browser_identifier": session.backend.browser_identifier,
        "created_at": session.created_at.isoformat(),
        "last_activity": session.last_activity.isoformat(),
        "expires_at": session.expires_at.isoformat(),
        # DynamoDB deletes the record after this time (epoch seconds), at the idle timeout or the cap.
        "ttl": int(ends_at(session, limits=limits).timestamp()) + TTL_GRACE_SECONDS,
        "active_tab": session.active_tab,
        "state": json.dumps(state, separators=(",", ":")),
    }


def from_record(record: dict[str, Any]) -> BrowserSession:
    state = json.loads(str(record["state"]))
    action, prompt_text = state["dialog"]
    return BrowserSession(
        handle=str(record["handle"]),
        owner=str(record["owner"]),
        backend=BackendSession(
            backend=str(record["backend"]),
            session_id=str(record["session_id"]),
            browser_identifier=str(record["browser_identifier"]),
        ),
        created_at=datetime.fromisoformat(str(record["created_at"])),
        last_activity=datetime.fromisoformat(str(record["last_activity"])),
        expires_at=datetime.fromisoformat(str(record["expires_at"])),
        active_tab=int(record["active_tab"]),
        refs={ref: ElementRef(ref, role, name, int(nth), text) for ref, role, name, nth, text in state["refs"]},
        refs_url=state["refs_url"],
        pending_dialog=PendingDialog(DialogAction(action), prompt_text),
        console=tuple(state["console"]),
        network=tuple(state["network"]),
    )

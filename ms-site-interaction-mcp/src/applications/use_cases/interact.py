"""The tools that act on a page: click, hover, type, fill a form, select, press a key, wait, dialogs.

Before acting, each tool checks, in this order:
- the site's access: on a read-only site only links and page tabs are clicked, and only keys that
  move around are pressed;
- protected fields: credentials and payment fields are never typed into;
- sensitive actions: a click (or a submit by Enter) on something labelled like a purchase, a message
  being sent, an account change or terms being accepted is refused, or held until the user approves
  it in their client. The approval is bound to that action on that element on that page.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from src.applications.dtos import ConfirmationNeeded, Outcome
from src.applications.errors import InvalidInputError
from src.applications.use_cases.browser_calls import BrowserCall, BrowserCalls
from src.domains import (
    SUBMIT_KEYS,
    Caller,
    DialogAction,
    ElementRef,
    PendingDialog,
    may_change,
    may_click,
    may_press,
)

MAX_FORM_FIELDS = 20


@dataclass(frozen=True)
class FieldValue:
    ref: str
    value: str  # text, or "true"/"false" for a checkbox, radio or switch


class InteractUseCase:
    def __init__(self, calls: BrowserCalls, *, max_wait_seconds: float) -> None:
        self._calls = calls
        self._max_wait_seconds = max_wait_seconds

    async def click(
        self, caller: Caller, handle: str, ref: str, *, double: bool, approved: str | None
    ) -> Outcome | ConfirmationNeeded:
        async with self._calls.attach(caller, handle) as call:
            element = call.element(ref)
            await call.refuse_unless(may_click(await call.access(), element), f"press {element.describe()}")
            if needed := await call.confirm(element, "click", approved):
                return needed
            await call.driver.click(element, double=double)
            return await _outcome(call, f"{'Double-clicked' if double else 'Clicked'} {element.describe()}.")

    async def hover(self, caller: Caller, handle: str, ref: str) -> Outcome:
        async with self._calls.attach(caller, handle) as call:
            element = call.element(ref)
            await call.driver.hover(element)
            return await _outcome(call, f"Hovering over {element.describe()}.")

    async def type(
        self, caller: Caller, handle: str, ref: str, text: str, *, submit: bool, approved: str | None
    ) -> Outcome | ConfirmationNeeded:
        async with self._calls.attach(caller, handle) as call:
            element = call.element(ref)
            await call.refuse_unless(may_change(await call.access()), "typing")
            await call.protect_field(element)
            if submit and (needed := await _confirm_submit(call, element, approved)):
                return needed
            await call.driver.type(element, text, submit=submit)
            done = f"Typed {len(text)} characters into {element.describe()}"
            return await _outcome(call, f"{done} and pressed Enter." if submit else f"{done}.")

    async def fill_form(self, caller: Caller, handle: str, fields: list[FieldValue]) -> Outcome:
        if not fields or len(fields) > MAX_FORM_FIELDS:
            raise InvalidInputError(f"Give between 1 and {MAX_FORM_FIELDS} fields.")
        async with self._calls.attach(caller, handle) as call:
            await call.refuse_unless(may_change(await call.access()), "filling in forms")
            elements = [(call.element(field.ref), field.value) for field in fields]
            for element, _ in elements:  # check them all before changing any
                await call.protect_field(element)
            for element, value in elements:
                await call.driver.fill(element, value)
            names = ", ".join(element.describe() for element, _ in elements)
            return await _outcome(call, f"Filled {len(elements)} field(s): {names}. The form was not submitted.")

    async def select(self, caller: Caller, handle: str, ref: str, values: list[str]) -> Outcome:
        if not values:
            raise InvalidInputError("Give at least one option to select.")
        async with self._calls.attach(caller, handle) as call:
            element = call.element(ref)
            await call.refuse_unless(may_change(await call.access()), "choosing options")
            await call.driver.select(element, tuple(values))
            return await _outcome(call, f"Selected {', '.join(values)} in {element.describe()}.")

    async def press(
        self, caller: Caller, handle: str, key: str, *, approved: str | None
    ) -> Outcome | ConfirmationNeeded:
        key = key.strip()
        if not key:
            raise InvalidInputError("Give a key, e.g. Enter, PageDown or Control+A.")
        async with self._calls.attach(caller, handle) as call:
            await call.refuse_unless(may_press(await call.access(), key), f"pressing {key}")
            if key in SUBMIT_KEYS and (needed := await _confirm_submit(call, None, approved)):
                return needed
            await call.driver.press(key)
            return await _outcome(call, f"Pressed {key}.")

    async def wait_for(
        self, caller: Caller, handle: str, *, text: str | None, text_gone: str | None, seconds: float | None
    ) -> Outcome:
        if not (text or text_gone or seconds):
            raise InvalidInputError("Give text to wait for, text to wait to disappear, or a number of seconds.")
        if seconds is not None and not 0 < seconds <= self._max_wait_seconds:
            raise InvalidInputError(f"Wait between 0 and {self._max_wait_seconds:g} seconds.")
        async with self._calls.attach(caller, handle) as call:
            await call.driver.wait_for(text=text, text_gone=text_gone, seconds=seconds)
            what = f'"{text}" appeared' if text else f'"{text_gone}" disappeared' if text_gone else f"{seconds:g} s"
            return await _outcome(call, f"Waited: {what}.")

    async def arm_dialog(self, caller: Caller, handle: str, *, accept: bool, prompt_text: str | None) -> str:
        """Sets how the next dialog is answered. Dialogs are dismissed unless this is called first."""
        session = await self._calls.load(caller, handle)
        action = DialogAction.ACCEPT if accept else DialogAction.DISMISS
        await self._calls.store.put(replace(session, pending_dialog=PendingDialog(action, prompt_text)))
        return (
            f"The next dialog on this page will be {'accepted' if accept else 'dismissed'}. "
            "Now repeat the action that opens it."
        )


async def _confirm_submit(
    call: BrowserCall, field: ElementRef | None, approved: str | None
) -> ConfirmationNeeded | None:
    """A submit by Enter is guarded like a click on the form's submit button."""
    label = await call.driver.form_submit_label(field)
    if not label:
        return None
    button = ElementRef(ref=field.ref if field else "focused", role="button", name=label, nth=0)
    return await call.confirm(button, "submit", approved)


async def _outcome(call: BrowserCall, summary: str) -> Outcome:
    state, notes = await call.finish()
    return Outcome(summary=summary, state=state, notes=notes)

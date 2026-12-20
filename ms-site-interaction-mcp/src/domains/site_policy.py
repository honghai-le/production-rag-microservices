"""Which sites may be opened and what an agent may do there (config/sites.yaml). No I/O here.

A URL is checked before every navigation and again for every hop of a redirect and for the page it
lands on. The host's DNS answer is checked by the use case (it needs I/O), with is_public_address.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from urllib.parse import urlsplit

from .models import Access, ElementRef, GuardMode, SensitiveKind
from .text import find_phrase

ALLOWED_SCHEMES = frozenset({"http", "https"})
# Pages a browser shows before anything is opened, or when a navigation is stopped.
BLANK_PAGES = frozenset({"about:blank", ""})


@dataclass(frozen=True)
class Site:
    domain: str
    include_subdomains: bool
    access: Access

    def covers(self, host: str) -> bool:
        return host == self.domain or (self.include_subdomains and host.endswith(f".{self.domain}"))


@dataclass(frozen=True)
class SensitiveRule:
    kind: SensitiveKind
    mode: GuardMode
    phrases: tuple[str, ...]


@dataclass(frozen=True)
class UrlVerdict:
    allowed: bool
    reason: str  # why not, in words an agent can act on; empty when allowed
    host: str = ""
    access: Access | None = None


@dataclass(frozen=True)
class Guard:
    kind: SensitiveKind
    mode: GuardMode
    phrase: str


@dataclass(frozen=True)
class SitePolicy:
    version: str
    sites: tuple[Site, ...]
    sensitive: tuple[SensitiveRule, ...]
    protected_fields: tuple[str, ...]
    asset_domains: tuple[str, ...] = ()  # network allowlist only; never opened as pages

    def access_for(self, host: str) -> Access | None:
        """The access of the most specific listed domain that covers the host, or None if none does."""
        matches = [site for site in self.sites if site.covers(host.lower().rstrip("."))]
        if not matches:
            return None
        return max(matches, key=lambda site: len(site.domain)).access

    def check_url(self, url: str) -> UrlVerdict:
        if url in BLANK_PAGES:  # nothing loaded yet: no host, no access
            return UrlVerdict(allowed=True, reason="")
        parts = urlsplit(url)
        if parts.scheme not in ALLOWED_SCHEMES:
            return UrlVerdict(allowed=False, reason=f"Only http and https pages can be opened, not {parts.scheme}:.")
        host = (parts.hostname or "").lower().rstrip(".")
        if not host:
            return UrlVerdict(allowed=False, reason="The URL has no host.")
        if parts.username or parts.password:
            return UrlVerdict(allowed=False, reason="URLs with a user name or password are not allowed.")
        if _is_ip_literal(host):
            return UrlVerdict(allowed=False, reason="Open sites by name; IP addresses are not allowed.", host=host)
        access = self.access_for(host)
        if access is None:
            return UrlVerdict(allowed=False, reason=f"{host} is not on the list of sites this assistant may open.",
                              host=host)
        return UrlVerdict(allowed=True, reason="", host=host, access=access)

    def access_at(self, url: str) -> Access | None:
        """Access on the page at url; None for a blank page or a page that is not allowed."""
        return self.check_url(url).access

    def guard_for(self, element: ElementRef) -> Guard | None:
        """The strictest rule whose phrase is in the element's accessible name, or None."""
        found = [
            Guard(rule.kind, rule.mode, phrase)
            for rule in self.sensitive
            if (phrase := find_phrase(element.label, rule.phrases))
        ]
        refusals = [guard for guard in found if guard.mode is GuardMode.REFUSE]
        return (refusals or found or [None])[0]

    def is_protected_field(self, element: ElementRef) -> bool:
        return find_phrase(element.label, self.protected_fields) is not None


def is_public_address(address: str) -> bool:
    """False for private, loopback, link-local (the instance metadata address too), reserved and multicast."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return ip.is_global and not ip.is_multicast


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return True

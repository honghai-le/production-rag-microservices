"""YAML text -> domain objects. Every rule here also runs in CI on config/sites.yaml, so a bad one never ships."""

from __future__ import annotations

import re
from typing import Any

import yaml

from src.applications.errors import InvalidConfigError
from src.domains import Access, GuardMode, SensitiveKind, SensitiveRule, Site, SitePolicy

# A bare host name: no scheme, port, path or wildcard. Subdomains are opted into per entry.
_DOMAIN = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")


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


def _domain(value: Any) -> str:
    domain = str(value).strip().lower()
    if not _DOMAIN.match(domain):
        raise InvalidConfigError(f"{value!r} is not a bare domain name (no scheme, port, path or *).")
    return domain


def parse_site_policy(text: str) -> SitePolicy:
    document = _document(text, "site policy")
    try:
        sites = tuple(
            Site(
                domain=_domain(entry["domain"]),
                include_subdomains=bool(entry.get("include_subdomains", False)),
                access=Access(entry["access"]),
            )
            for entry in document["sites"]
        )
        sensitive = tuple(
            SensitiveRule(kind=SensitiveKind(kind), mode=GuardMode(rule["mode"]), phrases=_strings(rule["phrases"]))
            for kind, rule in (document.get("sensitive_actions") or {}).items()
        )
        policy = SitePolicy(
            version=str(document["version"]),
            sites=sites,
            sensitive=sensitive,
            protected_fields=_strings(document.get("protected_fields")),
            asset_domains=tuple(_domain(domain) for domain in document.get("asset_domains") or ()),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise InvalidConfigError("The site policy is missing a field or has a wrong value.", cause=exc) from exc

    if not policy.sites:
        raise InvalidConfigError("The site policy lists no sites.")
    domains = [site.domain for site in policy.sites]
    if len(domains) != len(set(domains)):
        raise InvalidConfigError("A domain is listed twice in the site policy.")
    if any(not rule.phrases for rule in policy.sensitive):
        raise InvalidConfigError("Every sensitive action needs at least one phrase.")
    return policy

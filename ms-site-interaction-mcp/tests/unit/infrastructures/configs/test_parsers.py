"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_bundled_sites_yaml_parses() -> None: ...


def test_domains_with_a_scheme_port_path_or_wildcard_are_rejected() -> None: ...


def test_a_domain_listed_twice_is_rejected() -> None: ...


def test_unknown_access_or_sensitive_kind_is_rejected() -> None: ...

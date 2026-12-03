from app.core.auth_stub import (
    CURRENT_USER_ID,
    MEMBERS,
    find_member,
    get_current_user,
    get_member,
    org_name,
    org_slug,
)


def test_org_defaults_to_demo_business() -> None:
    assert org_name() == "Demo Business"
    assert org_slug() == "demo-business"
    assert len(MEMBERS) >= 3


def test_org_name_is_configurable(monkeypatch) -> None:
    from app import config

    config.get_settings.cache_clear()
    monkeypatch.setenv("DEMO_ORG_NAME", "Corner Bakery")
    try:
        assert org_name() == "Corner Bakery"
    finally:
        config.get_settings.cache_clear()


def test_current_user_resolves() -> None:
    user = get_current_user()
    assert user.id == CURRENT_USER_ID
    assert user.role == "admin"
    assert user.name


def test_find_member_substring_case_insensitive() -> None:
    hits = find_member("STAFF")
    assert {m.id for m in hits} == {"demo_staff"}


def test_find_member_empty_query_returns_all() -> None:
    assert len(find_member("")) == len(MEMBERS)


def test_get_member_known_and_unknown() -> None:
    assert get_member("demo_owner") is not None
    assert get_member("nonexistent") is None

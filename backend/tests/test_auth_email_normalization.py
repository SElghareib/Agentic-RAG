from app.api.routes.auth import normalize_email


def test_normalize_email_strips_whitespace_and_ignores_case():
    assert normalize_email("  User.Name@Example.COM  ") == "user.name@example.com"


def test_normalize_email_handles_unicode_casefolding():
    assert normalize_email("Straße@Example.com") == "strasse@example.com"

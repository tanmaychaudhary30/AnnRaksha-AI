"""Server-owned reviewer enrollment for the restricted hosted demo."""
import os


def _emails(name: str) -> set[str]:
    return {value.strip().lower() for value in os.getenv(name, "").split(",") if value.strip()}


def review_enabled() -> bool:
    return all(os.getenv(key, "").strip().lower() in {"1", "true", "yes"}
               for key in ("ANNRAKSHA_HOSTED_DEMO", "ANNRAKSHA_EXPERT_REVIEW_ENABLED"))


def reviewer_emails() -> tuple[str, ...]:
    if not review_enabled():
        return ()
    return tuple(sorted(_emails("ANNRAKSHA_EXPERT_REVIEWERS") & _emails("ANNRAKSHA_DEMO_ALLOWED_EMAILS")))


def reviewer_for(user: dict) -> str:
    email = str(user.get("email") or "").strip().lower()
    if user.get("email_verified") is True and user.get("id") and email in reviewer_emails():
        return email
    return ""


def review_available(database) -> bool:
    return review_enabled() and database.backend == "postgres"

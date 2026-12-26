"""Consent-based internal expert handoff, no AI calls or external notifications."""
import base64
from datetime import datetime, timezone
import json
from uuid import uuid4

from services.database import DatabaseAccessError, DatabaseUnavailableError
from services.review_access import reviewer_emails, reviewer_for, review_available

OUTCOMES = {
    "inconclusive": "Inconclusive",
    "more_evidence_needed": "More evidence required",
    "hypotheses_supported": "Some hypotheses supported",
    "alternative_hypotheses": "Alternative hypotheses to consider",
}
STATUSES = {
    "pending": "Pending", "under_review": "Under review",
    "reviewed": "Reviewed", "withdrawn": "Withdrawn",
}
MAX_PHOTO_BYTES = 10 * 1024 * 1024
MAX_SNAPSHOT_BYTES = 256 * 1024
META = ("id, investigation_id, reviewer_email, crop, status, created_at, "
        "started_at, reviewed_at, withdrawn_at, outcome, feedback")


class ReviewInputError(ValueError):
    pass


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def build_snapshot(case):
    report = case.get("report")
    if report is None or report.crop != case["crop"]:
        raise ReviewInputError("Only a saved, validated investigation can be shared.")
    # Keep raw profile, contact details, private field metadata, and raw
    # additional_context out. Farmer free text and model text may still contain
    # personal data: show exact payload and require explicit consent.
    return {
        "investigation_id": case["id"], "crop": case["crop"],
        "problem_description": case["problem_description"],
        "symptom_progression": case["symptom_progression"],
        "affected_parts": case["affected_parts"],
        "fertilizer_history": case["fertilizer_history"],
        "irrigation_information": case["irrigation_information"],
        "ai_report": report.model_dump(mode="json", exclude={"visual_input_fingerprint"}),
    }


def package_photos(images):
    total = sum(len(item["image_data"]) for item in images)
    if total > MAX_PHOTO_BYTES:
        raise ReviewInputError("Shared sample photos must total at most 10 MiB.")
    result = []
    for image in images:
        if image["mime_type"] not in {"image/jpeg", "image/png", "image/webp"}:
            raise ReviewInputError("Unsupported photo type for review; share the report without photos.")
        result.append({"mime_type": image["mime_type"],
                       "data": base64.b64encode(image["image_data"]).decode("ascii")})
    return result


class ExpertReviewService:
    def __init__(self, database, user):
        if not review_available(database) or not user.get("id") or user.get("email_verified") is not True:
            raise DatabaseAccessError("Expert review requires an authenticated hosted account.")
        self.db = database
        self.actor = str(user["id"])
        self.email = str(user.get("email") or "").strip().lower()
        if not self.email:
            raise DatabaseAccessError("Verified email required.")
        self.reviewer = reviewer_for(user)
        # A supplied identity must match the trusted DB session's scope.
        if database._farmer_id != self.actor or database._reviewer_email != self.reviewer:
            raise DatabaseAccessError("Review actor mismatch.")

    def _assert_schema(self):
        row = self.db.connection.execute(
            "SELECT row_security_active('annraksha.expert_reviews'::regclass) AS active"
        ).fetchone()
        if not row or not row["active"]:
            raise DatabaseUnavailableError("Expert review schema is not ready.")

    def recipients(self):
        return tuple(email for email in reviewer_emails() if email != self.email)

    def preview(self, case_id, *, include_photos=False):
        case = self.db.get_investigation(self.actor, case_id)
        snapshot = build_snapshot(case)
        if len(json.dumps(snapshot, ensure_ascii=False).encode("utf-8")) > MAX_SNAPSHOT_BYTES:
            raise ReviewInputError("The review snapshot exceeds the demo size limit.")
        images = (package_photos(self.db.get_investigation_images(self.actor, case_id))
                  if include_photos else [])
        return snapshot, images

    def request(self, case_id, recipient, *, consent, include_photos=False):
        if consent is not True or recipient not in self.recipients():
            raise ReviewInputError("Choose an approved reviewer other than yourself and consent to sharing.")
        snapshot, photos = self.preview(case_id, include_photos=include_photos)
        now = _now()
        with self.db._operation():
            self._assert_schema()
            self.db.connection.execute("""
                INSERT INTO expert_reviews
                (id, farmer_id, investigation_id, reviewer_email, crop, status,
                 snapshot_json, photos_json, consent_at, created_at)
                VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?)
                ON CONFLICT(investigation_id, reviewer_email) DO NOTHING
                """, ("REV-" + uuid4().hex.upper(), self.actor, case_id, recipient,
                      snapshot["crop"], json.dumps(snapshot, ensure_ascii=False),
                      json.dumps(photos), now, now))
            row = self.db.connection.execute(
                "SELECT " + META + " FROM expert_reviews WHERE farmer_id = ? AND investigation_id = ? AND reviewer_email = ?",
                (self.actor, case_id, recipient)).fetchone()
            if not row:
                raise DatabaseAccessError("Review request unavailable.")
            return dict(row)

    def list_mine(self):
        with self.db._operation():
            self._assert_schema()
            return [dict(row) for row in self.db.connection.execute(
                "SELECT " + META + " FROM expert_reviews WHERE farmer_id = ? ORDER BY created_at DESC",
                (self.actor,)).fetchall()]

    def _require_reviewer(self):
        if not self.reviewer:
            raise DatabaseAccessError("Reviewer access is not approved.")

    def list_assigned(self):
        self._require_reviewer()
        with self.db._operation():
            self._assert_schema()
            return [dict(row) for row in self.db.connection.execute(
                "SELECT " + META + """ FROM expert_reviews WHERE reviewer_email = ?
                AND farmer_id <> ? AND status <> 'withdrawn'
                AND (reviewer_subject IS NULL OR reviewer_subject = ?) ORDER BY created_at DESC""",
                (self.reviewer, self.actor, self.actor)).fetchall()]

    def get_assigned(self, review_id):
        self._require_reviewer()
        with self.db._operation():
            self._assert_schema()
            row = self.db.connection.execute(
                "SELECT " + META + """, snapshot_json, photos_json FROM expert_reviews WHERE id = ?
                AND reviewer_email = ? AND farmer_id <> ? AND status <> 'withdrawn'
                AND (reviewer_subject IS NULL OR reviewer_subject = ?)""",
                (review_id, self.reviewer, self.actor, self.actor)).fetchone()
            if not row:
                raise DatabaseAccessError("Review unavailable.")
            data = dict(row)
            data["snapshot"] = json.loads(data.pop("snapshot_json"))
            data["photos"] = json.loads(data.pop("photos_json"))
            return data

    def _transition(self, sql, params):
        with self.db._operation():
            self._assert_schema()
            result = self.db.connection.execute(sql, params)
            if result.rowcount != 1:
                raise DatabaseAccessError("Review status changed or access denied. Refresh and try again.")

    def start(self, review_id):
        self._require_reviewer()
        self._transition("""UPDATE expert_reviews SET status = 'under_review',
            reviewer_subject = ?, started_at = ? WHERE id = ? AND reviewer_email = ?
            AND farmer_id <> ? AND status = 'pending' AND reviewer_subject IS NULL""",
            (self.actor, _now(), review_id, self.reviewer, self.actor))

    def submit(self, review_id, outcome, feedback, *, attest):
        self._require_reviewer()
        if (attest is not True or outcome not in OUTCOMES or not isinstance(feedback, str)
                or not 1 <= len(feedback.strip()) <= 6000):
            raise ReviewInputError("Select an outcome, enter human feedback and attest to your review.")
        self._transition("""UPDATE expert_reviews SET status = 'reviewed', reviewed_at = ?,
            outcome = ?, feedback = ? WHERE id = ? AND reviewer_email = ? AND farmer_id <> ?
            AND status = 'under_review' AND reviewer_subject = ?""",
            (_now(), outcome, feedback.strip(), review_id, self.reviewer, self.actor, self.actor))

    def withdraw(self, review_id):
        self._transition("""UPDATE expert_reviews SET status = 'withdrawn', withdrawn_at = ?
            WHERE id = ? AND farmer_id = ? AND status IN ('pending', 'under_review')""",
            (_now(), review_id, self.actor))

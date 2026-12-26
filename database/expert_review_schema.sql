-- Additive migration: does not alter existing farmer, field or report data.
SET LOCAL search_path TO annraksha, pg_catalog;

CREATE TABLE IF NOT EXISTS expert_reviews (
    id TEXT PRIMARY KEY,
    farmer_id TEXT NOT NULL REFERENCES farmers(id),
    investigation_id TEXT NOT NULL,
    reviewer_email TEXT NOT NULL CHECK (reviewer_email = lower(reviewer_email)),
    crop TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'under_review', 'reviewed', 'withdrawn')),
    snapshot_json TEXT NOT NULL,
    photos_json TEXT NOT NULL DEFAULT '[]',
    consent_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    reviewer_subject TEXT,
    started_at TEXT,
    reviewed_at TEXT,
    withdrawn_at TEXT,
    outcome TEXT CHECK (outcome IN ('inconclusive','more_evidence_needed','hypotheses_supported','alternative_hypotheses')),
    feedback TEXT CHECK (char_length(feedback) BETWEEN 1 AND 6000),
    FOREIGN KEY (investigation_id, farmer_id) REFERENCES investigations(id, farmer_id),
    UNIQUE (investigation_id, reviewer_email),
    CHECK ((status = 'reviewed' AND reviewer_subject IS NOT NULL AND started_at IS NOT NULL
            AND reviewed_at IS NOT NULL AND outcome IS NOT NULL AND feedback IS NOT NULL)
           OR (status <> 'reviewed' AND reviewed_at IS NULL AND outcome IS NULL AND feedback IS NULL)),
    CHECK ((status = 'withdrawn') = (withdrawn_at IS NOT NULL)),
    CHECK ((reviewer_subject IS NULL) = (started_at IS NULL)),
    CHECK (status <> 'pending' OR reviewer_subject IS NULL),
    CHECK (status <> 'under_review' OR reviewer_subject IS NOT NULL),
    CHECK (reviewer_subject IS NULL OR reviewer_subject <> farmer_id)
);
CREATE INDEX IF NOT EXISTS idx_review_owner ON expert_reviews(farmer_id, created_at);
CREATE INDEX IF NOT EXISTS idx_review_recipient ON expert_reviews(reviewer_email, status, created_at);

ALTER TABLE expert_reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE expert_reviews FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS review_read ON expert_reviews;
CREATE POLICY review_read ON expert_reviews FOR SELECT TO annraksha_app USING (
    farmer_id = nullif(current_setting('annraksha.farmer_id', true), '')
    OR (status <> 'withdrawn'
        AND reviewer_email = nullif(current_setting('annraksha.reviewer_email', true), '')
        AND (reviewer_subject IS NULL OR reviewer_subject = nullif(current_setting('annraksha.farmer_id', true), ''))
        AND farmer_id <> nullif(current_setting('annraksha.farmer_id', true), ''))
);
DROP POLICY IF EXISTS review_create ON expert_reviews;
CREATE POLICY review_create ON expert_reviews FOR INSERT TO annraksha_app WITH CHECK (
    farmer_id = nullif(current_setting('annraksha.farmer_id', true), '')
    AND status = 'pending' AND reviewer_subject IS NULL
    AND reviewer_email <> (SELECT lower(email) FROM farmers WHERE id = farmer_id)
);
DROP POLICY IF EXISTS review_update ON expert_reviews;
CREATE POLICY review_update ON expert_reviews FOR UPDATE TO annraksha_app
    USING (farmer_id = nullif(current_setting('annraksha.farmer_id', true), '')
        OR (reviewer_email = nullif(current_setting('annraksha.reviewer_email', true), '')
            AND farmer_id <> nullif(current_setting('annraksha.farmer_id', true), '')
            AND status IN ('pending', 'under_review')
            AND (reviewer_subject IS NULL OR reviewer_subject = nullif(current_setting('annraksha.farmer_id', true), ''))))
    WITH CHECK (farmer_id = nullif(current_setting('annraksha.farmer_id', true), '')
        OR (reviewer_email = nullif(current_setting('annraksha.reviewer_email', true), '')
            AND reviewer_subject = nullif(current_setting('annraksha.farmer_id', true), '')
            AND farmer_id <> nullif(current_setting('annraksha.farmer_id', true), '')
            AND status IN ('under_review', 'reviewed')));

-- Immutable snapshots and constrained state transitions. The application role
-- is trusted to set actor context from authenticated Google claims.
CREATE OR REPLACE FUNCTION annraksha.validate_review_transition() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, annraksha AS $$
DECLARE
    actor TEXT := nullif(current_setting('annraksha.farmer_id', true), '');
    recipient TEXT := nullif(current_setting('annraksha.reviewer_email', true), '');
BEGIN
    IF actor = OLD.farmer_id AND OLD.status IN ('pending', 'under_review') AND NEW.status = 'withdrawn'
       AND NEW.withdrawn_at IS NOT NULL
       AND NEW.reviewer_subject IS NOT DISTINCT FROM OLD.reviewer_subject
       AND NEW.started_at IS NOT DISTINCT FROM OLD.started_at
       AND NEW.outcome IS NULL AND NEW.feedback IS NULL AND NEW.reviewed_at IS NULL THEN
        RETURN NEW;
    END IF;
    IF actor <> OLD.farmer_id AND recipient = OLD.reviewer_email
       AND OLD.status = 'pending' AND NEW.status = 'under_review'
       AND NEW.reviewer_subject = actor AND NEW.started_at IS NOT NULL THEN
        RETURN NEW;
    END IF;
    IF actor <> OLD.farmer_id AND recipient = OLD.reviewer_email
       AND OLD.status = 'under_review' AND NEW.status = 'reviewed'
       AND OLD.reviewer_subject = actor AND NEW.reviewer_subject = actor
       AND NEW.started_at IS NOT DISTINCT FROM OLD.started_at
       AND NEW.reviewed_at IS NOT NULL AND NEW.outcome IS NOT NULL
       AND NEW.feedback IS NOT NULL AND length(btrim(NEW.feedback)) > 0 THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'Review transition denied' USING ERRCODE = '42501';
END;
$$;
DROP TRIGGER IF EXISTS review_transition_guard ON expert_reviews;
CREATE TRIGGER review_transition_guard BEFORE UPDATE ON expert_reviews
    FOR EACH ROW EXECUTE FUNCTION annraksha.validate_review_transition();

REVOKE ALL ON expert_reviews FROM PUBLIC, annraksha_app;
GRANT SELECT ON expert_reviews TO annraksha_app;
GRANT INSERT (id, farmer_id, investigation_id, reviewer_email, crop, status,
              snapshot_json, photos_json, consent_at, created_at) ON expert_reviews TO annraksha_app;
GRANT UPDATE (status, reviewer_subject, started_at, reviewed_at, withdrawn_at,
              outcome, feedback) ON expert_reviews TO annraksha_app;

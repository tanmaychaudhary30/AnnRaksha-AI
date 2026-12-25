-- Apply with the administrative setup script, never with app credentials.
-- Private schema, no Data API exposure or grants to browser-facing roles.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'annraksha_app') THEN
        CREATE ROLE annraksha_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
    END IF;
END $$;
CREATE SCHEMA IF NOT EXISTS annraksha;
REVOKE ALL ON SCHEMA annraksha FROM PUBLIC;
GRANT USAGE ON SCHEMA annraksha TO annraksha_app;
SET LOCAL search_path TO annraksha, pg_catalog;

CREATE TABLE IF NOT EXISTS farmers (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    picture TEXT,
    phone TEXT,
    language TEXT NOT NULL DEFAULT 'en',
    district TEXT,
    state TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fields (
    id TEXT PRIMARY KEY,
    farmer_id TEXT NOT NULL,
    name TEXT NOT NULL,
    crop TEXT NOT NULL,
    location TEXT,
    area TEXT,
    season TEXT,
    growing_season TEXT,
    details TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (farmer_id) REFERENCES farmers(id),
    UNIQUE (id, farmer_id)
);

CREATE TABLE IF NOT EXISTS investigations (
    id TEXT PRIMARY KEY,
    farmer_id TEXT NOT NULL,
    field_id TEXT NOT NULL,
    crop TEXT NOT NULL,
    problem_description TEXT NOT NULL,
    symptom_progression TEXT,
    affected_parts TEXT NOT NULL,
    fertilizer_history TEXT,
    irrigation_information TEXT,
    additional_context TEXT,
    language TEXT NOT NULL,
    status TEXT NOT NULL,
    report_json TEXT,
    retrieved_evidence_json TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (farmer_id) REFERENCES farmers(id),
    FOREIGN KEY (field_id, farmer_id) REFERENCES fields(id, farmer_id),
    UNIQUE (id, farmer_id)
);

CREATE TABLE IF NOT EXISTS investigation_images (
    id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL,
    farmer_id TEXT NOT NULL,
    original_name TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    image_data BYTEA NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (investigation_id, farmer_id) REFERENCES investigations(id, farmer_id),
    FOREIGN KEY (farmer_id) REFERENCES farmers(id)
);

CREATE INDEX IF NOT EXISTS idx_fields_farmer
    ON fields(farmer_id);
CREATE INDEX IF NOT EXISTS idx_investigations_farmer
    ON investigations(farmer_id, created_at);
CREATE INDEX IF NOT EXISTS idx_investigations_field
    ON investigations(field_id, created_at);
CREATE INDEX IF NOT EXISTS idx_images_investigation
    ON investigation_images(investigation_id);

ALTER TABLE farmers ENABLE ROW LEVEL SECURITY;
ALTER TABLE farmers FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS farmer_scope ON farmers;
CREATE POLICY farmer_scope ON farmers TO annraksha_app
    USING (id = nullif(current_setting('annraksha.farmer_id', true), ''))
    WITH CHECK (id = nullif(current_setting('annraksha.farmer_id', true), ''));
REVOKE ALL ON farmers FROM PUBLIC, annraksha_app;
GRANT SELECT, INSERT, UPDATE ON farmers TO annraksha_app;

ALTER TABLE fields ENABLE ROW LEVEL SECURITY;
ALTER TABLE fields FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS farmer_scope ON fields;
CREATE POLICY farmer_scope ON fields TO annraksha_app
    USING (farmer_id = nullif(current_setting('annraksha.farmer_id', true), ''))
    WITH CHECK (farmer_id = nullif(current_setting('annraksha.farmer_id', true), ''));
REVOKE ALL ON fields FROM PUBLIC, annraksha_app;
GRANT SELECT, INSERT ON fields TO annraksha_app;

ALTER TABLE investigations ENABLE ROW LEVEL SECURITY;
ALTER TABLE investigations FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS farmer_scope ON investigations;
CREATE POLICY farmer_scope ON investigations TO annraksha_app
    USING (farmer_id = nullif(current_setting('annraksha.farmer_id', true), ''))
    WITH CHECK (farmer_id = nullif(current_setting('annraksha.farmer_id', true), ''));
REVOKE ALL ON investigations FROM PUBLIC, annraksha_app;
GRANT SELECT, INSERT ON investigations TO annraksha_app;

ALTER TABLE investigation_images ENABLE ROW LEVEL SECURITY;
ALTER TABLE investigation_images FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS farmer_scope ON investigation_images;
CREATE POLICY farmer_scope ON investigation_images TO annraksha_app
    USING (farmer_id = nullif(current_setting('annraksha.farmer_id', true), ''))
    WITH CHECK (farmer_id = nullif(current_setting('annraksha.farmer_id', true), ''));
REVOKE ALL ON investigation_images FROM PUBLIC, annraksha_app;
GRANT SELECT, INSERT ON investigation_images TO annraksha_app;

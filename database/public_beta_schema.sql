-- Additive migration. No existing case tables or policies are modified.
-- Private ledgers accessed only through tightly scoped server-side functions.
CREATE TABLE IF NOT EXISTS annraksha.beta_members (
    subject TEXT PRIMARY KEY,
    admitted_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE IF NOT EXISTS annraksha.beta_requests (
    id TEXT PRIMARY KEY,
    subject TEXT NOT NULL REFERENCES annraksha.beta_members(subject),
    started_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    released_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS beta_requests_started ON annraksha.beta_requests(started_at);
CREATE INDEX IF NOT EXISTS beta_requests_subject_started ON annraksha.beta_requests(subject, started_at);
REVOKE ALL ON annraksha.beta_members, annraksha.beta_requests FROM PUBLIC, annraksha_app, anon, authenticated, service_role;

CREATE OR REPLACE FUNCTION annraksha.beta_admit(cap INTEGER) RETURNS BOOLEAN
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
DECLARE actor TEXT := nullif(current_setting('annraksha.farmer_id', true), '');
BEGIN
    IF actor IS NULL OR length(actor) > 255 OR cap IS NULL OR cap NOT BETWEEN 1 AND 100 THEN RETURN false; END IF;
    PERFORM pg_advisory_xact_lock(61821623);
    IF EXISTS (SELECT 1 FROM annraksha.beta_members WHERE subject=actor) THEN RETURN true; END IF;
    IF (SELECT count(*) FROM annraksha.beta_members) >= cap THEN RETURN false; END IF;
    INSERT INTO annraksha.beta_members(subject) VALUES(actor);
    RETURN true;
END $$;

CREATE OR REPLACE FUNCTION annraksha.beta_reserve(request_id TEXT, user_day INTEGER,
    global_day INTEGER, global_minute INTEGER, global_total INTEGER) RETURNS TEXT
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
DECLARE actor TEXT := nullif(current_setting('annraksha.farmer_id', true), '');
        ts TIMESTAMPTZ;
BEGIN
    IF actor IS NULL OR request_id IS NULL OR request_id !~ '^[0-9a-f]{32}$'
       OR user_day IS NULL OR global_day IS NULL OR global_minute IS NULL OR global_total IS NULL
       OR user_day NOT BETWEEN 1 AND 30 OR global_day NOT BETWEEN 1 AND 500
       OR global_minute NOT BETWEEN 1 AND 20 OR global_total NOT BETWEEN 1 AND 1000
       OR user_day > global_day OR global_minute > global_day OR global_day > global_total
       THEN RETURN 'denied'; END IF;
    PERFORM pg_advisory_xact_lock(61821623);
    ts := clock_timestamp();
    IF NOT EXISTS (SELECT 1 FROM annraksha.beta_members WHERE subject=actor) THEN RETURN 'denied'; END IF;
    IF (SELECT count(*) FROM annraksha.beta_requests) >= global_total THEN RETURN 'total'; END IF;
    IF (SELECT count(*) FROM annraksha.beta_requests WHERE started_at > ts - interval '24 hours') >= global_day THEN RETURN 'day'; END IF;
    IF (SELECT count(*) FROM annraksha.beta_requests WHERE subject=actor AND started_at > ts - interval '24 hours') >= user_day THEN RETURN 'user'; END IF;
    IF (SELECT count(*) FROM annraksha.beta_requests WHERE started_at > ts - interval '60 seconds') >= global_minute THEN RETURN 'minute'; END IF;
    -- At most one live beta provider call; reclaim only after a crashed worker's 15-min lease.
    IF EXISTS (SELECT 1 FROM annraksha.beta_requests WHERE released_at IS NULL AND started_at > ts - interval '15 minutes') THEN RETURN 'busy'; END IF;
    INSERT INTO annraksha.beta_requests(id,subject,started_at) VALUES(request_id,actor,ts);
    RETURN 'ok';
END $$;

CREATE OR REPLACE FUNCTION annraksha.beta_release(request_id TEXT) RETURNS VOID
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog AS $$
    UPDATE annraksha.beta_requests SET released_at=clock_timestamp()
    WHERE id=request_id AND subject=nullif(current_setting('annraksha.farmer_id',true),'')
      AND released_at IS NULL;
$$;
REVOKE ALL ON FUNCTION annraksha.beta_admit(integer) FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION annraksha.beta_reserve(text,integer,integer,integer,integer) FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION annraksha.beta_release(text) FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION annraksha.beta_admit(integer) TO annraksha_app;
GRANT EXECUTE ON FUNCTION annraksha.beta_reserve(text,integer,integer,integer,integer) TO annraksha_app;
GRANT EXECUTE ON FUNCTION annraksha.beta_release(text) TO annraksha_app;

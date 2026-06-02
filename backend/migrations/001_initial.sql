-- OpenOutages: PostgreSQL schema
-- Run once: psql -U openoutages -d openoutages -f migrations/001_initial.sql

-- Extensions
CREATE EXTENSION IF NOT EXISTS pg_trgm;   -- trigram similarity for area search

-- Core tables

CREATE TABLE IF NOT EXISTS pincodes (
    pincode     CHAR(6)           PRIMARY KEY,
    area_name   TEXT              NOT NULL,
    district    TEXT              NOT NULL,
    state       TEXT              NOT NULL DEFAULT 'Karnataka',
    discom      TEXT,
    lat         DOUBLE PRECISION,
    lon         DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS reports (
    id              UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    pincode         CHAR(6)       NOT NULL REFERENCES pincodes(pincode),
    type            TEXT          NOT NULL,
    reason          TEXT,
    reporter_hash   CHAR(32)      NOT NULL,
    source          TEXT          NOT NULL DEFAULT 'web',
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT NOW(),

    CONSTRAINT ck_report_type   CHECK (type   IN ('OUTAGE','AVAILABLE')),
    CONSTRAINT ck_report_reason CHECK (reason IN ('weather','maintenance','unknown') OR reason IS NULL)
);

CREATE INDEX IF NOT EXISTS idx_reports_pincode_time   ON reports (pincode,       created_at DESC);
CREATE INDEX IF NOT EXISTS idx_reports_reporter_time  ON reports (reporter_hash, created_at DESC);

-- Aggregated status tables (refreshed by the aggregator job)

CREATE TABLE IF NOT EXISTS pincode_status (
    pincode              CHAR(6)       PRIMARY KEY REFERENCES pincodes(pincode),
    status               TEXT          NOT NULL DEFAULT 'NO_DATA',
    outage_count_30m     INTEGER       NOT NULL DEFAULT 0,
    available_count_30m  INTEGER       NOT NULL DEFAULT 0,
    last_report_at       TIMESTAMPTZ,
    updated_at           TIMESTAMPTZ   NOT NULL DEFAULT NOW(),

    CONSTRAINT ck_ps_status CHECK (status IN ('OUTAGE','POSSIBLE_OUTAGE','AVAILABLE','NO_DATA'))
);

CREATE TABLE IF NOT EXISTS district_health (
    district        TEXT          PRIMARY KEY,
    state           TEXT          NOT NULL DEFAULT 'Karnataka',
    total_pincodes  INTEGER       NOT NULL DEFAULT 0,
    available_count INTEGER       NOT NULL DEFAULT 0,
    outage_count    INTEGER       NOT NULL DEFAULT 0,
    possible_count  INTEGER       NOT NULL DEFAULT 0,
    no_data_count   INTEGER       NOT NULL DEFAULT 0,
    health_pct      NUMERIC(5,2)  NOT NULL DEFAULT 100.0,
    updated_at      TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

-- Planned outages (scraped from DISCOM websites)

CREATE TABLE IF NOT EXISTS planned_outages (
    id              UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    discom          TEXT          NOT NULL,
    district        TEXT,
    affected_areas  TEXT[]        NOT NULL DEFAULT '{}',
    pincodes        TEXT[]        NOT NULL DEFAULT '{}',
    start_time      TIMESTAMPTZ,
    end_time        TIMESTAMPTZ,
    reason          TEXT,
    source_url      TEXT,
    raw_text        TEXT,
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_planned_discom_start ON planned_outages (discom, start_time);

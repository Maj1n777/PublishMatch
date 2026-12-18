PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS genres (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (trim(name) <> '')
) STRICT;

CREATE TABLE IF NOT EXISTS platforms (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (trim(name) <> '')
) STRICT;

CREATE TABLE IF NOT EXISTS development_stages (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (trim(name) <> '')
) STRICT;

CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (trim(name) <> '')
) STRICT;

CREATE TABLE IF NOT EXISTS cooperation_formats (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (trim(name) <> '')
) STRICT;

CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL CHECK (trim(title) <> ''),
    description TEXT NOT NULL,
    genre_id INTEGER NOT NULL REFERENCES genres(id),
    platform_id INTEGER NOT NULL REFERENCES platforms(id),
    stage_id INTEGER NOT NULL REFERENCES development_stages(id),
    needs_funding INTEGER NOT NULL CHECK (needs_funding IN (0, 1)),
    preferred_format_id INTEGER NOT NULL REFERENCES cooperation_formats(id),
    is_demo INTEGER NOT NULL DEFAULT 0 CHECK (is_demo IN (0, 1))
) STRICT;

CREATE TABLE IF NOT EXISTS publishers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (trim(name) <> ''),
    description TEXT NOT NULL,
    provides_funding INTEGER NOT NULL CHECK (provides_funding IN (0, 1)),
    is_demo INTEGER NOT NULL DEFAULT 0 CHECK (is_demo IN (0, 1))
) STRICT;

CREATE TABLE IF NOT EXISTS project_services (
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    service_id INTEGER NOT NULL REFERENCES services(id),
    PRIMARY KEY (project_id, service_id)
) STRICT;

CREATE TABLE IF NOT EXISTS publisher_genres (
    publisher_id INTEGER NOT NULL REFERENCES publishers(id) ON DELETE CASCADE,
    genre_id INTEGER NOT NULL REFERENCES genres(id),
    games_published INTEGER NOT NULL DEFAULT 0 CHECK (games_published >= 0),
    PRIMARY KEY (publisher_id, genre_id)
) STRICT;

CREATE TABLE IF NOT EXISTS publisher_platforms (
    publisher_id INTEGER NOT NULL REFERENCES publishers(id) ON DELETE CASCADE,
    platform_id INTEGER NOT NULL REFERENCES platforms(id),
    PRIMARY KEY (publisher_id, platform_id)
) STRICT;

CREATE TABLE IF NOT EXISTS publisher_stages (
    publisher_id INTEGER NOT NULL REFERENCES publishers(id) ON DELETE CASCADE,
    stage_id INTEGER NOT NULL REFERENCES development_stages(id),
    PRIMARY KEY (publisher_id, stage_id)
) STRICT;

CREATE TABLE IF NOT EXISTS publisher_services (
    publisher_id INTEGER NOT NULL REFERENCES publishers(id) ON DELETE CASCADE,
    service_id INTEGER NOT NULL REFERENCES services(id),
    PRIMARY KEY (publisher_id, service_id)
) STRICT;

CREATE TABLE IF NOT EXISTS publisher_formats (
    publisher_id INTEGER NOT NULL REFERENCES publishers(id) ON DELETE CASCADE,
    format_id INTEGER NOT NULL REFERENCES cooperation_formats(id),
    PRIMARY KEY (publisher_id, format_id)
) STRICT;

-- Веса задаются в целых процентах для каждого проекта.
CREATE TABLE IF NOT EXISTS project_weights (
    project_id INTEGER PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE,
    genre INTEGER NOT NULL DEFAULT 20 CHECK (genre BETWEEN 0 AND 100),
    marketing INTEGER NOT NULL DEFAULT 20 CHECK (marketing BETWEEN 0 AND 100),
    cooperation INTEGER NOT NULL DEFAULT 20 CHECK (cooperation BETWEEN 0 AND 100),
    funding INTEGER NOT NULL DEFAULT 20 CHECK (funding BETWEEN 0 AND 100),
    experience INTEGER NOT NULL DEFAULT 20 CHECK (experience BETWEEN 0 AND 100),
    CHECK (genre + marketing + cooperation + funding + experience = 100)
) STRICT;

CREATE TABLE IF NOT EXISTS offers (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    publisher_id INTEGER NOT NULL REFERENCES publishers(id) ON DELETE RESTRICT,
    funding_minor_units INTEGER NOT NULL CHECK (funding_minor_units >= 0),
    currency TEXT NOT NULL CHECK (currency GLOB '[A-Z][A-Z][A-Z]'),
    developer_share_percent REAL NOT NULL CHECK (developer_share_percent BETWEEN 0 AND 100),
    ip_terms TEXT NOT NULL CHECK (trim(ip_terms) <> ''),
    marketing_commitments TEXT NOT NULL CHECK (trim(marketing_commitments) <> ''),
    duration_months INTEGER NOT NULL CHECK (duration_months > 0),
    additional_terms TEXT NOT NULL DEFAULT ''
) STRICT;

CREATE INDEX IF NOT EXISTS offers_project_idx ON offers(project_id);
CREATE INDEX IF NOT EXISTS offers_publisher_idx ON offers(publisher_id);

CREATE TABLE IF NOT EXISTS seed_history (
    name TEXT PRIMARY KEY
) STRICT;

-- Tables for lead_generation_db. Safe to run more than once.
-- Note: IF NOT EXISTS does not change a table that already exists.
BEGIN;

CREATE TABLE IF NOT EXISTS companies (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name             TEXT,
    website_url      TEXT,
    -- Normalized website domain, used to detect duplicate companies.
    -- NULL is allowed: a directory may list a company with no website.
    domain           TEXT UNIQUE CHECK (domain = lower(domain)),
    contact_page_url TEXT,
    about_page_url   TEXT,
    address          TEXT,
    location         TEXT,
    industry         TEXT,
    description      TEXT,
    source_url       TEXT NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS company_emails (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies (id) ON DELETE CASCADE,
    email      TEXT NOT NULL CHECK (email = lower(email)),
    source_url TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (company_id, email)
);

CREATE TABLE IF NOT EXISTS company_phones (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies (id) ON DELETE CASCADE,
    phone      TEXT NOT NULL,
    source_url TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (company_id, phone)
);

CREATE TABLE IF NOT EXISTS company_social_links (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies (id) ON DELETE CASCADE,
    platform   TEXT NOT NULL,
    url        TEXT NOT NULL,
    source_url TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (company_id, url)
);

CREATE TABLE IF NOT EXISTS scraping_jobs (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    keyword       TEXT,
    location      TEXT,
    status        TEXT NOT NULL DEFAULT 'pending'
                  CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    error_message TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at    TIMESTAMPTZ,
    finished_at   TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS scraping_sources (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    job_id        BIGINT NOT NULL REFERENCES scraping_jobs (id) ON DELETE CASCADE,
    -- Deleting a company keeps the job history.
    company_id    BIGINT REFERENCES companies (id) ON DELETE SET NULL,
    url           TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'pending'
                  CHECK (status IN ('pending', 'success', 'failed', 'skipped')),
    error_message TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    scraped_at    TIMESTAMPTZ,
    UNIQUE (job_id, url)
);

-- The UNIQUE constraints above already index company_id and job_id.
CREATE INDEX IF NOT EXISTS idx_companies_created_at
    ON companies (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_sources_company_id
    ON scraping_sources (company_id);

COMMIT;

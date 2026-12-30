CREATE TABLE crawler_schedulers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  target_type text NOT NULL CHECK (target_type IN ('job','competition')),
  source_slug text REFERENCES crawl_sources(slug) ON DELETE SET NULL,
  keywords text[] NOT NULL DEFAULT '{}',
  limit_per_source integer NOT NULL DEFAULT 10 CHECK (limit_per_source BETWEEN 1 AND 100),
  interval_minutes integer NOT NULL DEFAULT 360 CHECK (interval_minutes >= 15),
  is_enabled boolean NOT NULL DEFAULT false,
  next_run_at timestamptz,
  last_run_at timestamptz,
  created_by uuid REFERENCES users(id) ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_crawler_schedulers_due
  ON crawler_schedulers (is_enabled, next_run_at)
  WHERE is_enabled = true;

CREATE TABLE crawl_jobs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  scheduler_id uuid REFERENCES crawler_schedulers(id) ON DELETE SET NULL,
  name text NOT NULL,
  target_type text NOT NULL CHECK (target_type IN ('job','competition')),
  source_slug text REFERENCES crawl_sources(slug) ON DELETE SET NULL,
  keywords text[] NOT NULL DEFAULT '{}',
  limit_per_source integer NOT NULL DEFAULT 10 CHECK (limit_per_source BETWEEN 1 AND 100),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','running','completed','failed','cancelled')),
  cancel_requested boolean NOT NULL DEFAULT false,
  progress_done integer NOT NULL DEFAULT 0,
  progress_total integer NOT NULL DEFAULT 0,
  summary_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  error_message text,
  triggered_by uuid REFERENCES users(id) ON DELETE SET NULL,
  started_at timestamptz,
  finished_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_crawl_jobs_status_created ON crawl_jobs (status, created_at);

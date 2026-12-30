INSERT INTO crawl_sources (slug, name, target_type, adapter_type, base_url, is_enabled) VALUES
  (
    'linkedin',
    'LinkedIn Jobs',
    'job',
    'playwright',
    'https://www.linkedin.com/jobs/search/?keywords=internship%20OR%20magang&location=Indonesia',
    true
  ),
  (
    'jobstreet',
    'Jobstreet Indonesia',
    'job',
    'playwright',
    'https://id.jobstreet.com/id/magang-jobs',
    true
  ),
  (
    'wellfound',
    'Wellfound',
    'job',
    'playwright',
    'https://wellfound.com/jobs',
    true
  ),
  (
    'remotive',
    'Remotive Remote Jobs API',
    'job',
    'json_api',
    'https://remotive.com/api/remote-jobs?limit=25',
    true
  )
ON CONFLICT (slug) DO UPDATE SET
  name = EXCLUDED.name,
  target_type = EXCLUDED.target_type,
  adapter_type = EXCLUDED.adapter_type,
  base_url = EXCLUDED.base_url;

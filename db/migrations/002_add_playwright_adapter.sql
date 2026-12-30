ALTER TABLE crawl_sources
  DROP CONSTRAINT IF EXISTS crawl_sources_adapter_type_check;

ALTER TABLE crawl_sources
  ADD CONSTRAINT crawl_sources_adapter_type_check
  CHECK (adapter_type IN ('search_api','json_api','rss','html_scraper','playwright','manual'));

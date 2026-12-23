-- Seed lokal saja. Password hash berikut sengaja berupa placeholder dan bukan kredensial nyata.
INSERT INTO study_programs (code, name, faculty, education_level) VALUES
  ('IF-S1', 'Informatika', 'Fakultas Teknik', 'S1'),
  ('SI-S1', 'Sistem Informasi', 'Fakultas Teknik', 'S1'),
  ('MN-S1', 'Manajemen', 'Fakultas Ekonomi dan Bisnis', 'S1'),
  ('IK-S1', 'Ilmu Komunikasi', 'Fakultas Ilmu Sosial dan Ilmu Politik', 'S1'),
  ('HK-S1', 'Hukum', 'Fakultas Hukum', 'S1'),
  ('TI-S1', 'Teknik Industri', 'Fakultas Teknik', 'S1')
ON CONFLICT (code) DO NOTHING;

INSERT INTO users (email, password_hash, role, is_active) VALUES
  ('admin@campusgrow.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'admin_cdc', true),
  ('student01@campusgrow.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'student', true),
  ('student02@campusgrow.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'student', true),
  ('student03@campusgrow.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'student', true),
  ('student04@campusgrow.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'student', true),
  ('student05@campusgrow.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'student', true),
  ('student06@campusgrow.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'student', true),
  ('student07@campusgrow.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'student', true),
  ('student08@campusgrow.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'student', true)
ON CONFLICT (email) DO NOTHING;

INSERT INTO students (user_id, nim, full_name, study_program_id, semester, interests, skills, experiences)
SELECT u.id, s.nim, s.full_name, p.id, s.semester, s.interests, s.skills, s.experiences
FROM (VALUES
  ('student01@campusgrow.local', 'DUMMY26001', 'Mahasiswa Dummy 01', 'IF-S1', 5, ARRAY['machine learning', 'data'], ARRAY['Python', 'SQL'], 'Proyek klasifikasi data kampus.'),
  ('student02@campusgrow.local', 'DUMMY26002', 'Mahasiswa Dummy 02', 'SI-S1', 6, ARRAY['product', 'analitik'], ARRAY['Figma', 'SQL'], 'Membuat prototipe dashboard.'),
  ('student03@campusgrow.local', 'DUMMY26003', 'Mahasiswa Dummy 03', 'MN-S1', 4, ARRAY['wirausaha', 'keuangan'], ARRAY['Excel', 'riset pasar'], 'Studi kasus usaha kecil.'),
  ('student04@campusgrow.local', 'DUMMY26004', 'Mahasiswa Dummy 04', 'IK-S1', 7, ARRAY['media', 'komunikasi'], ARRAY['penulisan', 'produksi konten'], 'Mengelola konten organisasi kampus.'),
  ('student05@campusgrow.local', 'DUMMY26005', 'Mahasiswa Dummy 05', 'HK-S1', 3, ARRAY['kebijakan publik', 'hak digital'], ARRAY['riset hukum', 'presentasi'], 'Rangkuman kajian hukum digital.'),
  ('student06@campusgrow.local', 'DUMMY26006', 'Mahasiswa Dummy 06', 'TI-S1', 8, ARRAY['rantai pasok', 'optimasi'], ARRAY['Python', 'Lean'], 'Pemetaan proses operasional.'),
  ('student07@campusgrow.local', 'DUMMY26007', 'Mahasiswa Dummy 07', 'IF-S1', 2, '{}'::text[], '{}'::text[], NULL),
  ('student08@campusgrow.local', 'DUMMY26008', 'Mahasiswa Dummy 08', 'SI-S1', 1, NULL::text[], NULL::text[], NULL)
) AS s(email, nim, full_name, program_code, semester, interests, skills, experiences)
JOIN users u ON u.email = s.email
JOIN study_programs p ON p.code = s.program_code
WHERE u.role = 'student' AND u.is_active
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO crawl_sources (slug, name, target_type, adapter_type, base_url, is_enabled) VALUES
  ('karirhub', 'KarirHub', 'job', 'html_scraper', NULL, true),
  ('cdc-rss', 'CDC RSS', 'job', 'rss', NULL, true),
  ('public-jsonld', 'Public JSON-LD', 'job', 'html_scraper', NULL, true),
  ('ddg-lomba-free', 'DuckDuckGo Lomba Free', 'competition', 'search_api', NULL, true),
  ('aggregator-lomba', 'Aggregator Lomba', 'competition', 'html_scraper', NULL, true),
  ('admin-manual', 'Admin Manual', 'competition', 'manual', NULL, true),
  ('serper-jobs', 'Serper Jobs', 'job', 'search_api', NULL, false),
  ('serper-lomba', 'Serper Lomba', 'competition', 'search_api', NULL, false)
ON CONFLICT (slug) DO NOTHING;

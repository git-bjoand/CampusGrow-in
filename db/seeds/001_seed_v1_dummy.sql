-- PLACEHOLDER DEV ONLY: seluruh akun/profil/konten di bawah sintetis, bukan data pribadi asli.
-- Password hash sengaja dummy; jangan gunakan sebagai kredensial produksi.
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
  ('dosen.ai@campusgrow.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'lecturer', true),
  ('dosen.bisnis@campusgrow.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'lecturer', true),
  ('partner.aktif@demo.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'stakeholder', true),
  ('partner.pending@demo.local', 'DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE', 'stakeholder', false)
ON CONFLICT (email) DO NOTHING;

INSERT INTO students (user_id, nim, full_name, study_program_id, semester, academic_status, interests, skills, experiences, portfolio_links, certificates, public_contact, open_to_discovery)
SELECT u.id, s.nim, s.full_name, p.id, s.semester, 'active', s.interests, s.skills, s.experiences, s.portfolio_links, s.certificates, s.public_contact, s.open_to_discovery
FROM (VALUES
  ('student01@campusgrow.local', 'DUMMY26001', 'Mahasiswa Dummy 01', 'IF-S1', 5, ARRAY['machine learning','data'], ARRAY['Python','SQL'], 'Proyek sintetis klasifikasi data untuk latihan portofolio.', '[{"title":"Demo analisis data","url":"https://example.test/portfolio/data-01"}]'::jsonb, '[{"title":"Dasar Python","issuer":"Demo Academy","year":2025}]'::jsonb, 'dummy01@campusgrow.local', true),
  ('student02@campusgrow.local', 'DUMMY26002', 'Mahasiswa Dummy 02', 'SI-S1', 6, ARRAY['product design','analitik'], ARRAY['Figma','SQL'], 'Prototipe dashboard fiktif untuk studi kasus kelas.', '[{"title":"Prototipe dashboard","url":"https://example.test/portfolio/dashboard-02"}]'::jsonb, '[{"title":"Pengantar UX","issuer":"Demo Academy","year":2025}]'::jsonb, 'dummy02@campusgrow.local', true),
  ('student03@campusgrow.local', 'DUMMY26003', 'Mahasiswa Dummy 03', 'MN-S1', 4, ARRAY['wirausaha','keuangan'], ARRAY['Excel','riset pasar'], 'Private: studi kasus bisnis simulasi.', '[]'::jsonb, '[]'::jsonb, NULL, false),
  ('student04@campusgrow.local', 'DUMMY26004', 'Mahasiswa Dummy 04', 'IK-S1', 7, ARRAY['media','komunikasi'], ARRAY['penulisan','produksi konten'], 'Private: latihan kampanye media fiktif.', '[]'::jsonb, '[]'::jsonb, NULL, false),
  ('student05@campusgrow.local', 'DUMMY26005', 'Mahasiswa Dummy 05', 'HK-S1', 3, '{}'::text[], '{}'::text[], NULL, '[]'::jsonb, '[]'::jsonb, NULL, false),
  ('student06@campusgrow.local', 'DUMMY26006', 'Mahasiswa Dummy 06', 'TI-S1', 2, '{}'::text[], '{}'::text[], NULL, '[]'::jsonb, '[]'::jsonb, NULL, false)
) AS s(email,nim,full_name,program_code,semester,interests,skills,experiences,portfolio_links,certificates,public_contact,open_to_discovery)
JOIN users u ON u.email = s.email AND u.role = 'student'
JOIN study_programs p ON p.code = s.program_code
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO lecturers (user_id, campus_staff_id, full_name, study_program_id, expertise, experiences, public_contact, open_to_supervision)
SELECT u.id, l.campus_staff_id, l.full_name, p.id, l.expertise, l.experiences, l.public_contact, l.open_to_supervision
FROM (VALUES
  ('dosen.ai@campusgrow.local', 'DUMMY-DOSEN-001', 'Dosen Dummy AI', 'IF-S1', ARRAY['AI','machine learning'], 'Pengalaman supervisi proyek sintetis.', 'dosen.ai@campusgrow.local', true),
  ('dosen.bisnis@campusgrow.local', 'DUMMY-DOSEN-002', 'Dosen Dummy Bisnis', 'MN-S1', ARRAY['bisnis','kewirausahaan'], 'Profil pengajar simulasi.', NULL, false)
) AS l(email,campus_staff_id,full_name,program_code,expertise,experiences,public_contact,open_to_supervision)
JOIN users u ON u.email = l.email AND u.role = 'lecturer'
LEFT JOIN study_programs p ON p.code = l.program_code
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO crawl_sources (slug, name, target_type, adapter_type, base_url, is_enabled) VALUES
  ('karirhub', 'KarirHub Publik', 'job', 'html_scraper', 'https://example.test/karirhub', true),
  ('cdc-rss', 'CDC RSS Demo', 'job', 'rss', 'https://example.test/cdc/feed.xml', true),
  ('public-jsonld', 'Lowongan Publik JSON-LD', 'job', 'html_scraper', 'https://example.test/jobs', true),
  ('kampus-karier', 'Papan Karier Publik Demo', 'job', 'json_api', 'https://example.test/api/jobs', true),
  ('ddg-lomba-free', 'Indeks Lomba Publik Demo', 'competition', 'search_api', 'https://example.test/search', true),
  ('aggregator-lomba', 'Aggregator Lomba Publik Demo', 'competition', 'html_scraper', 'https://example.test/competitions', true),
  ('serper-jobs', 'Serper Jobs (berbayar)', 'job', 'search_api', NULL, false),
  ('serper-lomba', 'Serper Lomba (berbayar)', 'competition', 'search_api', NULL, false)
ON CONFLICT (slug) DO NOTHING;

INSERT INTO jobs (platform_origin, kind, source_url, application_url, title, company, location, work_mode, tags, content, content_hash, status, posted_at, valid_until)
VALUES
  ('demo-local', 'internship', 'https://example.test/jobs/data-intern-demo', 'https://example.test/apply/data-intern-demo', 'Intern Data Analyst (Demo)', 'Contoh Labs', 'Bandung', 'hybrid', ARRAY['data','SQL'], 'Lowongan magang sintetis untuk uji UI/API lokal. Placeholder dev, bukan lowongan nyata.', 'demo-job-data-intern-v1', 'published', now(), now() + interval '21 days'),
  ('demo-local', 'job', 'https://example.test/jobs/junior-product-demo', 'https://example.test/apply/junior-product-demo', 'Junior Product Associate (Demo)', 'Simulasi Digital', 'Jakarta', 'remote', ARRAY['product','research'], 'Lowongan fiktif untuk pengujian pencarian dan chat lokal.', 'demo-job-product-v1', 'published', now(), now() + interval '21 days')
ON CONFLICT (source_url) DO NOTHING;

INSERT INTO competitions (source_url, registration_url, title, organizer, category, team_mode, tags, fee_text, prize_text, content, eligibility, eligibility_quote, campus_eligible, ai_confidence, discovered_keyword, deadline_at, content_hash, status)
VALUES
  ('https://example.test/competitions/innovation-demo', 'https://example.test/register/innovation-demo', 'Tantangan Inovasi Kampus (Demo)', 'Demo Foundation', 'teknologi', 'team', ARRAY['inovasi','teknologi'], 'Gratis (simulasi)', 'Hadiah simulasi', 'Lomba sintetis untuk pengujian UI/API lokal; bukan acara nyata.', 'Mahasiswa aktif perguruan tinggi.', 'Terbuka untuk mahasiswa aktif.', true, 0.98, 'lomba inovasi', now() + interval '14 days', 'demo-comp-published-v1', 'published'),
  ('https://example.test/competitions/ai-review-demo', NULL, 'Kompetisi AI untuk Tinjauan Admin (Demo)', 'Demo Research Club', 'riset_kti', 'both', ARRAY['AI','riset'], 'Belum diverifikasi', NULL, 'Data lomba sintetis dengan kelayakan perlu tinjauan manusia sebelum publikasi.', NULL, 'Kutipan sumber demo: peserta merupakan mahasiswa aktif; verifikasi cakupan kampus diperlukan.', false, 0.72, 'kompetisi AI', now() + interval '30 days', 'demo-comp-hitl-v1', 'draft')
ON CONFLICT (source_url) DO NOTHING;

INSERT INTO whatsapp_broadcasts (competition_id, target_group_id, delivery_mode, status, rendered_message)
SELECT c.id, 'demo-students', 'manual', 'queued', 'Placeholder dev: informasi lomba sintetis ' || c.title
FROM competitions c
WHERE c.source_url = 'https://example.test/competitions/innovation-demo'
ON CONFLICT (competition_id) DO NOTHING;

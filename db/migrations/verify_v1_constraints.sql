BEGIN;
DO $$
DECLARE
  c uuid;
  a uuid;
BEGIN
  INSERT INTO competitions (source_url,title,content,content_hash,status)
  VALUES ('https://example.test/draft','Draft','Konten','h1','draft') RETURNING id INTO c;
  BEGIN
    UPDATE competitions SET status='published' WHERE id=c;
    RAISE EXCEPTION 'Draft tidak valid lolos publish';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  INSERT INTO competitions (source_url,registration_url,title,content,content_hash,status,campus_eligible,eligibility,deadline_at)
  VALUES ('https://example.test/valid','https://example.test/apply','Valid','Konten','h2','published',true,'Mahasiswa aktif',now()+interval '7 days') RETURNING id INTO c;
  BEGIN
    INSERT INTO whatsapp_broadcasts (competition_id,target_group_id,status,rendered_message)
    VALUES (c,'demo','sent','Pesan');
    RAISE EXCEPTION 'sent tanpa sent_at lolos';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
  INSERT INTO whatsapp_broadcasts (competition_id,target_group_id,rendered_message) VALUES (c,'demo','Pesan');
  BEGIN
    INSERT INTO whatsapp_broadcasts (competition_id,target_group_id,rendered_message) VALUES (c,'demo','Duplikat');
    RAISE EXCEPTION 'Broadcast duplikat lolos';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;

  INSERT INTO users (email,password_hash,role,is_active) VALUES ('test@example.test','x','student',true) RETURNING id INTO a;
  BEGIN
    INSERT INTO chat_sessions (user_id,messages) VALUES (a,'{}'::jsonb);
    RAISE EXCEPTION 'chat_sessions menerima messages non-array';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
  BEGIN
    INSERT INTO agent_pending_actions (user_id,action_type,proposed_payload,summary,status,resolved_at)
    VALUES (a,'update_profile','{}','Uji','approved',NULL);
    RAISE EXCEPTION 'Action resolved tanpa resolved_at lolos';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
  INSERT INTO chat_sessions (user_id) VALUES (a);
  DELETE FROM users WHERE id = a;
  IF EXISTS (SELECT 1 FROM chat_sessions WHERE user_id = a) THEN
    RAISE EXCEPTION 'chat_sessions tidak terhapus cascade';
  END IF;
END $$;

DO $$
DECLARE
  u uuid;
BEGIN
  -- academic_master: role CHECK melarang nilai di luar ('student','lecturer')
  BEGIN
    INSERT INTO academic_master (role, academic_id, campus_email, full_name, department)
    VALUES ('stakeholder','BADID','bad@example.test','X','Y');
    RAISE EXCEPTION 'academic_master.role CHECK lolos untuk stakeholder';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- academic_master: academic_id unik
  INSERT INTO academic_master (role, academic_id, campus_email, full_name, department)
  VALUES ('student','AMID-1','am1@example.test','Amir Dummy','Fakultas Teknik') RETURNING id INTO u;
  BEGIN
    INSERT INTO academic_master (role, academic_id, campus_email, full_name, department)
    VALUES ('student','AMID-1','am1b@example.test','Budi Dummy','Fakultas Teknik');
    RAISE EXCEPTION 'academic_master.academic_id duplikat lolos';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;

  -- academic_master: campus_email unik
  BEGIN
    INSERT INTO academic_master (role, academic_id, campus_email, full_name, department)
    VALUES ('lecturer','AMID-2','am1@example.test','Citra Dummy','Fakultas Teknik');
    RAISE EXCEPTION 'academic_master.campus_email duplikat lolos';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;

  -- academic_master: claimed_by_user_id unik (satu user hanya mengklaim satu master)
  INSERT INTO users (email,password_hash,role,is_active) VALUES ('claimer@example.test','x','student',true) RETURNING id INTO u;
  UPDATE academic_master SET claimed_by_user_id = u, claimed_at = now() WHERE academic_id = 'AMID-1';
  BEGIN
    INSERT INTO academic_master (role, academic_id, campus_email, full_name, department, claimed_by_user_id, claimed_at)
    VALUES ('student','AMID-3','am3@example.test','Dewi Dummy','Fakultas Teknik', u, now());
    RAISE EXCEPTION 'academic_master.claimed_by_user_id duplikat lolos';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;

  -- academic_master: claimed_by_user_id REFERENCES users(id) ON DELETE SET NULL
  DELETE FROM users WHERE id = u;
  SELECT claimed_by_user_id INTO u FROM academic_master WHERE academic_id = 'AMID-1';
  IF u IS NOT NULL THEN
    RAISE EXCEPTION 'ON DELETE SET NULL pada academic_master.claimed_by_user_id tidak berjalan';
  END IF;
END $$;

DO $$
DECLARE
  s uuid;
  l uuid;
  b boolean;
  j jsonb;
BEGIN
  -- students: show_whatsapp_to_public default false
  INSERT INTO users (email,password_hash,role,is_active) VALUES ('wa-student@example.test','x','student',true) RETURNING id INTO s;
  INSERT INTO students (user_id, nim, full_name, study_program_id, semester)
  SELECT s, 'DUMMYWA1', 'WA Test Mhs', p.id, 5 FROM study_programs p WHERE p.code = 'IF-S1' LIMIT 1;
  SELECT show_whatsapp_to_public INTO b FROM students WHERE user_id = s;
  IF b IS DISTINCT FROM false THEN
    RAISE EXCEPTION 'students.show_whatsapp_to_public default bukan false';
  END IF;
  BEGIN
    UPDATE students SET profile_items = '{}'::jsonb WHERE user_id = s;
    RAISE EXCEPTION 'students.profile_items menerima object';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
  SELECT profile_items INTO j FROM students WHERE user_id = s;
  IF jsonb_typeof(j) <> 'array' THEN
    RAISE EXCEPTION 'students.profile_items bukan array';
  END IF;

  -- lecturers: show_whatsapp_to_public default false
  INSERT INTO users (email,password_hash,role,is_active) VALUES ('wa-lecturer@example.test','x','lecturer',true) RETURNING id INTO l;
  INSERT INTO lecturers (user_id, campus_staff_id, full_name)
  VALUES (l, 'DUMMYWA-L1', 'WA Test Dosen');
  SELECT show_whatsapp_to_public INTO b FROM lecturers WHERE user_id = l;
  IF b IS DISTINCT FROM false THEN
    RAISE EXCEPTION 'lecturers.show_whatsapp_to_public default bukan false';
  END IF;
  BEGIN
    UPDATE lecturers SET profile_items = '{}'::jsonb WHERE user_id = l;
    RAISE EXCEPTION 'lecturers.profile_items menerima object';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
  SELECT profile_items INTO j FROM lecturers WHERE user_id = l;
  IF jsonb_typeof(j) <> 'array' THEN
    RAISE EXCEPTION 'lecturers.profile_items bukan array';
  END IF;
END $$;
ROLLBACK;

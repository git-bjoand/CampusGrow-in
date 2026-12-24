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
  INSERT INTO agent_pending_actions (user_id,action_type,proposed_payload,summary,status,resolved_at)
  VALUES (a,'update_profile','{}','Uji','approved',NULL);
  RAISE EXCEPTION 'Action resolved tanpa resolved_at lolos';
EXCEPTION WHEN check_violation THEN NULL;
END $$;
ROLLBACK;

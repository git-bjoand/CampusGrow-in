BEGIN;
DO $$
DECLARE
  comp_id uuid;
  draft_id uuid;
BEGIN
  -- 1. Draft lomba tanpa deadline_at boleh tersimpan
  INSERT INTO competitions (source_url, title, content, content_hash, status)
  VALUES ('https://example.test/draft', 'Draft Uji', 'Konten uji', 'hash-draft', 'draft')
  RETURNING id INTO draft_id;

  -- 2. Publish lomba tanpa bukti kelayakan kampus harus gagal
  BEGIN
    UPDATE competitions
    SET status = 'published'
    WHERE id = draft_id;
    RAISE EXCEPTION 'Lomba tanpa bukti kampus lolos published';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- 3. Lomba valid dengan opens_at = NULL boleh published
  INSERT INTO competitions (source_url, registration_url, title, content, content_hash,
                            status, opens_at, deadline_at, campus_eligible, eligibility)
  VALUES ('https://example.test/eligible', 'https://example.test/apply',
          'Lomba Uji Valid', 'Konten valid', 'hash-valid',
          'published', NULL, now() + interval '7 days', true,
          'Terbuka untuk mahasiswa aktif semua perguruan tinggi')
  RETURNING id INTO comp_id;

  -- 4. whatsapp_broadcasts dengan status = 'sent' tanpa sent_at harus gagal
  BEGIN
    INSERT INTO whatsapp_broadcasts (competition_id, target_group_id, status, rendered_message)
    VALUES (comp_id, 'group-test', 'sent', 'Pesan uji');
    RAISE EXCEPTION 'Broadcast sent tanpa sent_at lolos';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- 5. Reservasi broadcast ganda untuk competition_id sama harus tertolak
  INSERT INTO whatsapp_broadcasts (competition_id, target_group_id, status, rendered_message)
  VALUES (comp_id, 'group-test', 'queued', 'Pesan uji');
  INSERT INTO whatsapp_broadcasts (competition_id, target_group_id, status, rendered_message)
  VALUES (comp_id, 'group-test', 'queued', 'Pesan uji')
  ON CONFLICT (competition_id) DO NOTHING;
  IF FOUND THEN
    RAISE EXCEPTION 'Reservasi broadcast ganda lolos';
  END IF;
END $$;
ROLLBACK;

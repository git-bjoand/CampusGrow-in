# Schema Database: Campus Talent Intelligence

Satu PostgreSQL + pgvector untuk satu kampus. Ini rancangan SQL, bukan migrasi yang sudah dijalankan. Ganti dimensi `vector(768)` dengan dimensi model sebelum membuat migrasi; seluruh embedding yang dibandingkan harus memakai model dan versi yang sama.

## 1. Akun dan profil

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email text UNIQUE NOT NULL,
  role text NOT NULL CHECK (role IN ('student', 'lecturer', 'stakeholder', 'admin_cdc')),
  is_active boolean NOT NULL DEFAULT false
);

CREATE TABLE students (
  user_id uuid PRIMARY KEY REFERENCES users,
  nim text UNIQUE NOT NULL,
  full_name text NOT NULL,
  study_program text NOT NULL,
  education_level text NOT NULL,
  semester integer CHECK (semester > 0),
  academic_status text NOT NULL,
  interests text[] NOT NULL DEFAULT '{}',
  skills text[] NOT NULL DEFAULT '{}',
  experiences text,
  open_to_research boolean NOT NULL DEFAULT false,
  open_to_competition boolean NOT NULL DEFAULT false,
  open_to_work boolean NOT NULL DEFAULT false,
  discovery_summary text,
  discovery_embedding vector(768)
);

CREATE TABLE lecturers (
  user_id uuid PRIMARY KEY REFERENCES users,
  campus_staff_id text UNIQUE NOT NULL,
  full_name text NOT NULL,
  study_program text,
  expertise text[] NOT NULL DEFAULT '{}',
  experiences text,
  discovery_summary text,
  discovery_embedding vector(768),
  open_to_supervision boolean NOT NULL DEFAULT false
);
```

Login internal menautkan akun ke identitas resmi yang diverifikasi kampus. Hanya admin dapat mengaktifkan akun stakeholder (`is_active = true`) setelah memeriksa identitas dan tujuan akses. Tidak perlu workflow organisasi atau tabel persetujuan terpisah. Backend menegakkan role, kepemilikan dan field yang boleh diedit. Skill dan pengalaman disimpan sebagai teks, tanpa taxonomy atau workflow sertifikat.

`discovery_summary` adalah ringkasan profil yang pengguna setujui untuk ditemukan; isinya tidak memuat nama, NIM, kontak, tautan pribadi, nilai/CV mentah atau detail yang langsung mengungkap identitas. Backend memakai `open_to_work` sebagai opt-in eksternal, bukan izin membuka kontak. Dosen/mahasiswa internal mendapat field tambahan yang diizinkan sesuai peran. Perubahan ringkasan menginvalidasi embedding lama. Tindak lanjut stakeholder melalui kontak CDC di konfigurasi kampus.

## 2. Loker dan magang

```sql
CREATE TABLE jobs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kind text NOT NULL CHECK (kind IN ('job', 'internship')),
  source_url text NOT NULL UNIQUE,
  application_url text NOT NULL,
  title text NOT NULL,
  company text,
  location text,
  work_mode text,
  content text NOT NULL,
  embedding vector(768),
  is_active boolean NOT NULL DEFAULT true,
  posted_at timestamptz,
  valid_until timestamptz NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX jobs_active_until ON jobs (valid_until) WHERE is_active;
```

`content` berisi ringkasan pekerjaan dan persyaratan asli, bukan HTML mentah. Satu embedding per listing. `valid_until` memakai deadline resmi atau batas umur berdasarkan tanggal posting/bukti masih aktif dari sumber. HTTP 200 tidak cukup untuk memperpanjang. Jika data waktu dan status tidak diketahui, jangan publikasikan sebagai loker aktif. Query chat memakai `is_active AND valid_until > now()`.

## 3. Lomba

```sql
CREATE TABLE competitions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source_url text NOT NULL UNIQUE,
  registration_url text,
  title text NOT NULL,
  organizer text,
  content text NOT NULL,
  eligibility text,
  campus_eligible boolean NOT NULL DEFAULT false,
  poster_url text,
  guidebook_url text,
  opens_at timestamptz,
  deadline_at timestamptz,
  embedding vector(768),
  is_active boolean NOT NULL DEFAULT false,
  updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK (opens_at IS NULL OR deadline_at IS NULL OR opens_at < deadline_at),
  CHECK (NOT is_active OR (
    campus_eligible AND NULLIF(btrim(eligibility), '') IS NOT NULL
    AND registration_url IS NOT NULL AND deadline_at IS NOT NULL
    AND opens_at IS NOT NULL
  ))
);

CREATE INDEX competitions_active_deadline ON competitions (deadline_at) WHERE is_active;
```

`content` berisi informasi penting, seperti tema, format, biaya dan hadiah jika tersedia. `eligibility` menyimpan syarat peserta sebagaimana disebutkan sumber. `campus_eligible` berarti setidaknya sebagian mahasiswa kampus ini berhak ikut; disimpulkan crawler dari syarat nyata, bukan kesamaan profil. Lomba internal kampus lain dilewati. Jika syarat kampus meragukan, buang atau simpan nonaktif sampai diperiksa.

`opens_at` memakai tanggal mulai resmi atau waktu konfirmasi bahwa pendaftaran sudah buka. Query chat dan bot untuk lomba yang bisa diikuti sekarang memakai `is_active AND campus_eligible AND opens_at <= now() AND deadline_at > now()`. Syarat pribadi seperti prodi/jenjang/semester ditampilkan dari `eligibility`; jika jelas tidak terpenuhi, jangan menyebut lomba sebagai rekomendasi siap diikuti. Tidak perlu memodelkan semua variasi syarat menjadi tabel atau JSON wajib. Gunakan zona waktu sumber/kampus untuk tanggal tanpa jam.

Kedua crawler memakai URL sumber kanonik untuk upsert. Gabungkan lintas portal hanya jika pasti listing yang sama. Perbarui embedding jika judul atau ringkasan berubah; invalidasi vektor lama secara atomik dengan perubahan teks. Upsert tidak boleh mengaktifkan kembali baris nonaktif secara otomatis; admin dapat mengaktifkannya kembali setelah data dikoreksi.

## 4. Broadcast WhatsApp

```sql
CREATE TABLE broadcasts (
  competition_id uuid PRIMARY KEY REFERENCES competitions,
  started_at timestamptz NOT NULL DEFAULT now(),
  sent_at timestamptz
);
```

Satu grup resmi dari konfigurasi. Bot memilih lomba aktif yang belum memiliki baris `broadcasts`, mereservasi baris secara unik, merender template langsung dari `competitions` dan mengirimnya. Isi `sent_at` setelah sukses. Baris tanpa `sent_at` berarti pengiriman belum terkonfirmasi; jangan ulang otomatis setelah timeout yang bisa berarti pesan telah terkirim. Hapus reservasi hanya jika dipastikan belum dikirim, agar dapat dicoba kembali. Tidak ada approval tiap broadcast atau duplikasi payload.

## 5. Audit minimum

```sql
CREATE TABLE audit_events (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  actor_id uuid REFERENCES users,
  action text NOT NULL,
  subject_id uuid,
  created_at timestamptz NOT NULL DEFAULT now()
);
```

Catat perubahan akses stakeholder, opt-in dan pencarian talenta sensitif tanpa menyalin isi profil atau chat. Terapkan retensi dan akses audit sesuai kebijakan kampus.

Histori chat persisten, tabel sumber/crawl run, vector index khusus dan banyak grup tidak wajib pada pilot. Gunakan konfigurasi, log worker dan konteks sesi chat. Tidak ada tabel undangan, laporan, sertifikat, workflow rekrutmen atau struktur tim.

## 6. Uji singkat

Jalankan setelah blok schema di database uji. Lomba tanpa kelayakan kampus tidak boleh aktif. Lomba dengan syarat yang jelas boleh aktif dan hanya bisa direservasi sekali untuk broadcast. Transaksi dibatalkan agar tidak meninggalkan data uji.

```postgresql
BEGIN;
DO $$
DECLARE
  eligible_id uuid;
BEGIN
  BEGIN
    INSERT INTO competitions (source_url, registration_url, title, content, is_active,
                              opens_at, deadline_at)
    VALUES ('https://example.test/unknown', 'https://example.test/apply',
            'Uji', 'Uji', true, now(), now() + interval '1 day');
    RAISE EXCEPTION 'Lomba tanpa bukti kampus lolos';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  INSERT INTO competitions (source_url, registration_url, title, content, is_active,
                            opens_at, deadline_at, campus_eligible, eligibility)
  VALUES ('https://example.test/eligible', 'https://example.test/apply',
          'Uji', 'Uji', true, now(), now() + interval '1 day', true,
          'Terbuka untuk mahasiswa dari semua perguruan tinggi')
  RETURNING id INTO eligible_id;

  INSERT INTO broadcasts (competition_id) VALUES (eligible_id);
  INSERT INTO broadcasts (competition_id) VALUES (eligible_id) ON CONFLICT DO NOTHING;
  IF FOUND THEN
    RAISE EXCEPTION 'Reservasi pengiriman ganda lolos';
  END IF;
END $$;
ROLLBACK;
```

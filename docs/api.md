# API Internal CampusGrow-in

> Untuk kontrak serah-terima backend lengkap (termasuk integrasi `services/engine`, status cookie `playwright`, registrasi stakeholder, dan mapping perbedaan field frontend), lihat [`docs/backend-contract.md`](backend-contract.md).

API ini melayani `apps/web` dan worker internal. MVP memakai master data akademik seed dummy, bukan API SIAKAD eksternal. `/chat` mendukung guest terbatas dan role login. UI memakai lima route kanonis; klik kartu membuka detail sesuai izin.

## Konvensi

- Base path `/api/v1`, JSON UTF-8, timestamp ISO-8601.
- Session cookie HttpOnly `cg_session`; role dan identitas ditentukan server dari session dan tabel `users`. Guest tanpa session login memakai cookie HttpOnly `cg_guest_id` (UUID v4, `SameSite=Lax`, `Path=/`, `Max-Age=2592000`) yang dibuat `apps/api` pada request pertama.
- Error: `{ "error": { "code": "FORBIDDEN", "message": "Akses ditolak." } }`.
- Status umum: `400`, `401`, `403`, `404`, `409`, `502`.

## Endpoint

| Method | Path | Akses | Perilaku |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | Publik | Cek ketersediaan API dan koneksi database. |
| `POST` | `/api/v1/auth/login` | Publik | Login `{email,password}` dan membuat session. |
| `POST` | `/api/v1/auth/claim` | Publik | Klaim akun student/lecturer dari `{email, academic_id, password}`. `role` tidak dipercaya dari client dan diambil dari `academic_master.role`. Transaksi atomik: cocokkan `academic_id` + `LOWER(campus_email)` ke `academic_master`; jika tidak cocok `404 ACADEMIC_RECORD_NOT_FOUND`; jika `claimed_by_user_id IS NOT NULL` → `409 ALREADY_CLAIMED`; jika email sudah ada di `users` → `409 EMAIL_ALREADY_USED`; validasi password ≥ 8 karakter → `400 INVALID_PASSWORD`; insert `users` (`role` dari master, `is_active=true`), tautkan profil `students`/`lecturers` dengan field akademik read-only, update `academic_master.claimed_by_user_id` & `claimed_at=now()`, lalu set cookie `cg_session`. Respons `201`: `{ "user": { "id", "email", "role", "full_name", "is_active": true } }`. |
| `POST` | `/api/v1/auth/logout` | Login | Mengakhiri session. |
| `GET` | `/api/v1/auth/me` | Login | Mengembalikan identitas, role, dan nama tampilan. |
| `GET` | `/api/v1/profile` | `student`, `lecturer` | Profil akademik read-only dan profil mandiri. |
| `PATCH` | `/api/v1/profile` | `student`, `lecturer` | Edit field mandiri yang diizinkan; field akademik ditolak. |
| `GET` | `/api/v1/jobs/:id` | Login | Detail pekerjaan/magang yang dapat ditampilkan. |
| `GET` | `/api/v1/competitions/:id` | Login | Detail lomba termasuk eligibility, kutipan, guidebook, dan URL daftar. |
| `POST` | `/api/v1/chat` | Publik (`guest`) atau Login | Chat; backend menentukan principal. Guest hanya boleh `search_students` dan proyeksi publik terbatas. Login memakai tool sesuai role. Guest tidak membuat row `chat_sessions`; percakapan login baru disimpan di `chat_sessions`. |
| `POST` | `/api/v1/agent-actions/:id/approve` | Pemilik action | Menjalankan usulan update profil setelah konfirmasi eksplisit. |
| `POST` | `/api/v1/agent-actions/:id/reject` | Pemilik action | Membatalkan usulan; profil tidak berubah. |
| `GET` | `/api/v1/admin/competitions` | `admin_cdc` | Daftar/filter `status=draft|published|rejected|archived`. |
| `GET` | `/api/v1/admin/jobs` | `admin_cdc` | Daftar loker; filter `status=draft|published|archived`, `platform`, `kind`, dan `q`. |
| `POST` | `/api/v1/admin/competitions/extract` | `admin_cdc` | Quick-Paste URL/teks dan menyimpan hasil ekstraksi sebagai draft. |
| `POST` | `/api/v1/admin/crawler/run` | `admin_cdc` | Memicu crawler manual untuk demo. |
| `PATCH` | `/api/v1/admin/competitions/:id` | `admin_cdc` | Edit, approve/publish, atau reject. Publish membuat antrean broadcast sesuai konfigurasi approval. |
| `PATCH` | `/api/v1/admin/jobs/:id` | `admin_cdc` | Publish sebagai pengecualian admin atau archive pekerjaan. |
| `GET` | `/api/v1/admin/broadcasts` | `admin_cdc` | Daftar antrean dan riwayat broadcast. |
| `POST` | `/api/v1/admin/broadcasts/:id/mark-sent` | `admin_cdc` | Tandai kiriman manual sebagai terkirim. |
| `POST` | `/api/v1/admin/broadcasts/:id/retry` | `admin_cdc` | Kembalikan failed ke queued setelah pengecekan duplikasi. |
| `GET` | `/api/v1/admin/sources` | `admin_cdc` | Status sumber crawler. |
| `GET` | `/api/v1/admin/stakeholders` | `admin_cdc` | Daftar akun stakeholder. |
| `PATCH` | `/api/v1/admin/stakeholders/:id` | `admin_cdc` | Setujui atau nonaktifkan akun stakeholder. |

Field yang dapat diedit langsung pada `PATCH /api/v1/profile` dibagi per role agar selaras dengan skema DB:

- `students`: `open_to_discovery` (default `false`), `show_whatsapp_to_public` (default `false`), `whatsapp_contact`, `interests`, `skills`, `profile_items`. Field akademik (NIM, prodi, semester, status akademik) read-only.
- `lecturers`: `open_to_supervision` (default `false`), `show_whatsapp_to_public` (default `false`), `whatsapp_contact`, `expertise`, `profile_items`. Field akademik (NIP/staff id, prodi) read-only.

`profile_items` adalah array item `{id, type, title, organization, period, description, project_url?, attachment_url?, attachment_label?}` dengan `type` `experience|project|achievement|publication`. Bukti opsional (file sertifikat/PDF atau URL proyek/DOI/Google Scholar) disimpan langsung pada item. Saat menjawab pertanyaan tentang prestasi/pengalaman/proyek, AI mengutip `description`, `project_url`, dan `attachment_label`/`attachment_url` dari item yang diizinkan. Tetap terapkan `open_to_discovery` dan batas guest/privacy; proyeksi guest tidak mengeluarkan `profile_items`.

`whatsapp_contact` adalah field kontak WhatsApp kanonis pada `students` dan `lecturers`. `show_whatsapp_to_public` mengatur apakah nomor tersebut boleh tampil ke guest/publik. Untuk usulan yang berasal dari chat, perubahan tidak diterapkan langsung: chat membuat pending action dan endpoint approve/reject menyelesaikannya.

## Batasan API (Jangan Over-Engineer)

Jangan menambah endpoint overview/analytics/chart seperti `/stats`, `/overview`, atau `/analytics`, penyimpanan histori guest di server, bookmark, tim, atau notifikasi. Guest mengirim sliding window maksimal 6 pesan tunggal terakhir (3 pasang user/assistant) dari browser; backend tidak menyimpan guest ke `chat_sessions`. MVP kuota guest: **10 pesan/hari** per `IP + guest_id` (reset pukul 00:00 WIB/UTC+7 pada counter in-memory MVP) dan rate limit **3 request/menit** per `IP + guest_id`, dengan counter ringan in-memory tanpa Redis wajib. Batas hasil guest maksimal 5 profil/query. Saat guest login di tengah hari, setelah login memakai cookie `cg_session`, limit guest tidak lagi berlaku untuk sesi terlogin dan percakapan baru mulai disimpan di `chat_sessions`; riwayat sementara browser tidak wajib dimigrasikan ke DB di MVP.

Kontrak JSON ringkas untuk frontend:

```json
POST /api/v1/chat
{
  "message": "...",
  "history": [{ "role": "user", "content": "..." }]
}
```

`history` opsional, maksimal 6 pesan tunggal terakhir (3 pasang user/assistant), stateless dan dikirim browser. Guest hanya boleh memanggil `search_students`, dengan filter `open_to_discovery=true` dan output nama, prodi, angkatan, ringkasan skill/minat, tautan publik, serta `whatsapp_contact` hanya jika `show_whatsapp_to_public=true`. Jangan kirim NIM, email kampus, IPK, proyek privat, dosen, atau loker/lomba internal. Role tiap pesan adalah `user` atau `assistant`. Bentuk kartu hasil dan rekomendasi:

```json
{
  "items": [
    { "type": "competition", "id": "uuid", "title": "...", "summary": "...", "deadline_at": "...", "registration_url": "..." },
    { "type": "job", "id": "uuid", "title": "...", "company": "...", "kind": "internship", "application_url": "..." },
    { "type": "student", "id": "uuid", "name": "...", "study_program": "...", "skills": ["SQL"] },
    { "type": "lecturer", "id": "uuid", "name": "...", "expertise": ["AI"], "open_to_supervision": true }
  ],
  "learning_recommendations": [{ "skill": "SQL", "reason": "...", "suggestion": "..." }]
}
```

Contoh payload `PATCH /api/v1/profile` untuk mahasiswa atau dosen:

```json
{
  "profile_items": [{ "id": "uuid", "type": "project", "title": "...", "organization": "...", "period": "...", "description": "...", "project_url": "https://example.test/project", "attachment_url": "https://example.test/file.pdf", "attachment_label": "PDF proyek" }]
}
```

### Chat dan HITL #2

Chat terautentikasi dapat memakai tool `search_competitions`, `search_jobs`, `analyze_skill_gap`, `search_lecturers`, `search_students`, dan `propose_profile_update` sesuai role. Guest allowlist hanya `search_students`; tool lain ditolak di server. Pencarian mahasiswa selalu mengecualikan profil dengan `open_to_discovery=false`; hasil dosen hanya mencakup dosen yang membuka supervisi. Proyeksi field mengikuti [arsitektur.md](arsitektur.md#privasi-dan-akses-pencarian).

Contoh response:

```json
{
  "answer": "Ada peluang yang sesuai dengan minat Anda.",
  "steps": [
    { "step": 1, "tool": "search_competitions", "summary": "Mencari lomba aktif berdasarkan minat." }
  ],
  "items": [
    { "type": "competition", "id": "uuid", "title": "Lomba contoh", "summary": "Ringkasan dari data tersimpan." }
  ],
  "learning_recommendations": [],
  "pending_action": {
    "id": "uuid",
    "action_type": "update_profile",
    "summary": "Menambahkan Python ke skills.",
    "proposed_payload": { "skills": ["Python"] }
  }
}
```

`steps` adalah trace yang ditampilkan dalam panel collapsible **Langkah Agen**. `items[]` hanya memuat kartu `competition`, `job`, `student`, atau `lecturer` yang dibangun dari baris DB. `learning_recommendations[]` diisi ketika pengguna meminta analisis skill gap. `pending_action` opsional dan hanya ada jika persetujuan HITL diperlukan. Approve menerapkan payload tervalidasi ke profil pemilik; reject hanya menyelesaikan action sebagai ditolak.

## Crawler dan administrasi

Admin melihat `ai_confidence` serta `eligibility_quote` pada draft; aturan threshold dan confidence-gate mengikuti [crawler-dan-wa.md](crawler-dan-wa.md). Penerbitan memasukkan kompetisi ke `whatsapp_broadcasts`, sementara `WA_REQUIRE_APPROVAL=true` menahan pengiriman sampai persetujuan yang dibutuhkan. Worker dan API berbagi database; ekstraksi Quick-Paste memanggil modul engine secara langsung, tanpa broker.

Schema terkait ada di [database-schema.md](database-schema.md), routing crawler dan state machine broadcast ada di [crawler-dan-wa.md](crawler-dan-wa.md), dan acuan deployment MVP (AWS EC2 `t3.small` + Supabase + scheduler *sleep-by-default*) ada di [deployment.md](deployment.md).

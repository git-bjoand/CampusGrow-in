# API Internal CampusGrow-in

API ini hanya untuk `apps/web` dan worker internal. MVP memakai data seed dummy, bukan API SIAKAD eksternal. UI berorientasi chat di `/chat`; klik kartu membuka modal detail yang dilayani `GET /api/v1/jobs/:id` atau `GET /api/v1/competitions/:id`.

## Konvensi

- Base path `/api/v1`, JSON UTF-8, timestamp ISO-8601.
- Session cookie HttpOnly; role dan identitas ditentukan server dari session dan tabel `users`.
- Error: `{ "error": { "code": "FORBIDDEN", "message": "Akses ditolak." } }`.
- Status umum: `400`, `401`, `403`, `404`, `409`, `502`.

## Endpoint

| Method | Path | Akses | Perilaku |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | Publik | Cek ketersediaan API dan koneksi database. |
| `POST` | `/api/v1/auth/login` | Publik | Login `{email,password}` dan membuat session. |
| `POST` | `/api/v1/auth/logout` | Login | Mengakhiri session. |
| `GET` | `/api/v1/auth/me` | Login | Mengembalikan identitas, role, dan nama tampilan. |
| `GET` | `/api/v1/profile` | `student` | Profil akademik dan profil mandiri; field akademik read-only. |
| `PATCH` | `/api/v1/profile` | `student` | Edit hanya field mandiri yang tercantum di bawah. Field akademik ditolak. |
| `GET` | `/api/v1/jobs/:id` | Login | Detail pekerjaan/magang yang dapat ditampilkan. |
| `GET` | `/api/v1/competitions/:id` | Login | Detail lomba termasuk eligibility, kutipan, guidebook, dan URL daftar. |
| `POST` | `/api/v1/chat` | Login | Chat, tool calling, langkah agen, kartu DB, dan rekomendasi belajar. |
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

Field yang dapat diedit langsung pada `PATCH /profile`: `interests`, `skills`, `experiences`, `portfolio_links`, `certificates`, `public_contact`, `open_to_discovery`. Untuk usulan yang berasal dari chat, perubahan tidak diterapkan langsung: chat membuat pending action dan endpoint approve/reject menyelesaikannya.

## Batasan API (Jangan Over-Engineer)

Jangan menambah endpoint overview/analytics/chart seperti `/stats`, `/overview`, atau `/analytics`, histori chat server, bookmark, tim, atau notifikasi. Daftar endpoint pada tabel di atas sudah final dan cukup untuk MVP.

Kontrak JSON ringkas untuk frontend:

```json
POST /api/v1/chat
{
  "message": "...",
  "history": [{ "role": "user", "content": "..." }]
}
```

`history` opsional, maksimal 6 pesan, stateless dan dikirim browser. Role tiap pesan adalah `user` atau `assistant`. Bentuk kartu hasil dan rekomendasi:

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

Array JSONB pada `PATCH /api/v1/profile`:

```json
{
  "portfolio_links": [{ "title": "...", "url": "..." }],
  "certificates": [{ "title": "...", "issuer": "...", "year": 2025, "url": "..." }]
}
```

### Chat dan HITL #2

Chat dapat memakai tool `search_competitions`, `search_jobs`, `analyze_skill_gap`, `search_lecturers`, `search_students`, dan `propose_profile_update`. Pencarian mahasiswa selalu mengecualikan profil dengan `open_to_discovery=false`; hasil dosen hanya mencakup dosen yang membuka supervisi. Proyeksi field mengikuti [arsitektur.md](arsitektur.md#privasi-dan-akses-pencarian).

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

Schema terkait ada di [database-schema.md](database-schema.md), sedangkan routing crawler dan state machine broadcast ada di [crawler-dan-wa.md](crawler-dan-wa.md).

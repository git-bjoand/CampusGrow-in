# Spesifikasi API Internal: CampusGrow-in

Dokumen ini mendefinisikan kontrak **API internal** (`apps/api`) yang dikonsumsi oleh UI (`apps/web`).

> **Batasan saat ini**: **tidak ada integrasi API ke SIAKAD atau sistem eksternal kampus.** Seluruh data `study_programs`, `users`, dan `students` diisi dari seed data dummy di `db/seeds/` (lihat [database-schema.md](database-schema.md)).

---

## 1. Konvensi Umum

- **Base path**: `/api/v1`
- **Format**: `application/json` (UTF-8), timestamp ISO-8601 dengan offset timezone (`+07:00` / `Z`).
- **Auth**: session cookie `HttpOnly` (atau Bearer token internal) yang diverifikasi server dari tabel `users`. Identitas dan role **tidak pernah** diterima dari body request.
- **Pagination**: cursor/limit (`?cursor=...&limit=20`, maks `limit=50`).
- **Format error standar**:

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "Akses ditolak untuk peran Anda."
  }
}
```

Kode status umum: `400` (validasi gagal), `401` (belum login), `403` (role/izin tidak cukup), `404` (data tidak ditemukan), `409` (konflik duplikasi), `502` (kegagalan upstream ekstraktor/LLM).

---

## 2. Daftar Endpoint V1

### Kesehatan Layanan (Operasional)

| Method | Path | Akses | Fungsi |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | Publik | Cek koneksi database PostgreSQL (`SELECT 1`) dan konfigurasi/ketersediaan endpoint LLM (`LLM_BASE_URL` / model). |

### Auth & Sesi (Data Akun Dummy Lokal)

| Method | Path | Akses | Fungsi |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/login` | Publik | Login dengan `{ email, password }`, set session. |
| `POST` | `/api/v1/auth/logout` | Login | Hapus session aktif. |
| `GET` | `/api/v1/auth/me` | Login | Info user aktif (`id`, `email`, `role`, `full_name`). |

### Profil Mahasiswa

| Method | Path | Akses | Fungsi |
| --- | --- | --- | --- |
| `GET` | `/api/v1/profile` | `student` | Ambil data akademik (read-only) dan profil mandiri mahasiswa. |
| `PATCH` | `/api/v1/profile` | `student` | Update **hanya** `interests`, `skills`, `experiences`, dan `open_to_discovery`. Field akademik dummy (`nim`, `full_name`, `study_program_id`, `semester`, `academic_status`) diabaikan/ditolak. |

### Feed Peluang (Query SQL Langsung — Tanpa LLM)

| Method | Path | Query Params | Fungsi |
| --- | --- | --- | --- |
| `GET` | `/api/v1/jobs` | `kind` (`job`\|`internship`), `work_mode` (`onsite`\|`remote`\|`hybrid`), `platform`, `q`, `sort` (`latest`\|`expiring`), `cursor`, `limit` | Daftar loker/magang aktif (`status = 'published' AND valid_until > now()`). |
| `GET` | `/api/v1/jobs/:id` | — | Detail satu loker/magang. |
| `GET` | `/api/v1/competitions` | `category`, `team_mode`, `q`, `sort` (`deadline`\|`latest`), `cursor`, `limit` | Daftar lomba aktif (`status = 'published' AND campus_eligible AND (opens_at IS NULL OR opens_at <= now()) AND deadline_at > now()`). |
| `GET` | `/api/v1/competitions/:id` | — | Detail satu lomba beserta `eligibility`, `eligibility_quote`, `guidebook_url`, dan `registration_url`. |

Contoh respons daftar (`GET /api/v1/competitions`):

```json
{
  "data": [
    {
      "id": "b1f2c3d4-0000-0000-0000-000000000001",
      "title": "Hackathon Inovasi Digital 2027",
      "organizer": "HMTI",
      "category": "teknologi",
      "team_mode": "team",
      "deadline_at": "2027-01-31T23:59:00+07:00",
      "fee_text": "Gratis",
      "registration_url": "https://example.id/daftar"
    }
  ],
  "next_cursor": null
}
```

### AI Chat Read-Only

| Method | Path | Akses | Fungsi |
| --- | --- | --- | --- |
| `POST` | `/api/v1/chat` | Login (`student`, V2: `lecturer`/`stakeholder`) | Menerima pertanyaan natural, memanggil fungsi baca DB yang diizinkan sesuai role, mengembalikan jawaban ringkas + kartu data asli dari DB. |

Contoh request:

```json
{
  "message": "Rekomendasi lomba AI atau data science yang masih buka",
  "mode": "auto",
  "history": [
    { "role": "user", "content": "Saya tertarik AI" },
    { "role": "assistant", "content": "Baik, saya akan mencari peluang terkait AI." }
  ]
}
```

> `mode`: `"auto"` (backend menentukan pakai profil atau query eksplisit) | `"general"` (tanpa personalisasi).
> `history` opsional, berisi maks. 6 pesan terakhir dengan format `[{"role": "user"|"assistant", "content": "..."}]`. Browser mengirimkannya secara stateless; riwayat chat tidak disimpan dalam tabel database. Backend otomatis memakai `search_tsv` (`tsvector`) saat `EMBEDDING_ENABLED=false`, atau hybrid `tsvector` + `pgvector` saat embedding aktif. Jika `LLM_ENABLED=false`, backend tetap mengembalikan hasil relevan dengan alasan berbasis template/rule.

Contoh response (`items[]` **selalu** dibangun backend dari baris DB, bukan dari teks buatan LLM):

```json
{
  "answer": "Ditemukan 1 lomba bidang AI/data yang masih buka dan sesuai minat Anda.",
  "intent": "search_competitions",
  "personalized": true,
  "items": [
    {
      "type": "competition",
      "id": "b1f2c3d4-0000-0000-0000-000000000001",
      "title": "National Data Science Challenge 2027",
      "subtitle": "Universitas Mitra • Tim",
      "summary": "Kompetisi analisis data dan machine learning untuk mahasiswa aktif.",
      "reason": "Cocok dengan minat AI/Data pada profil Anda.",
      "deadline_at": "2027-01-28T23:59:00+07:00",
      "url": "https://example.id/daftar",
      "meta": {
        "category": "teknologi",
        "eligibility": "Mahasiswa aktif D3/D4/S1 se-Indonesia"
      }
    }
  ]
}
```

Jika tidak ada data yang cocok, `items` bernilai `[]` dan `answer` menyatakan jujur bahwa belum ada hasil di database (tanpa browsing atau mengarang).

### Admin CDC (`role = admin_cdc`)

| Method | Path | Fungsi |
| --- | --- | --- |
| `GET` | `/api/v1/admin/competitions` | List lomba dengan filter `status` (`draft`\|`published`\|`rejected`\|`archived`). |
| `POST` | `/api/v1/admin/competitions/extract` | Input `{ "url": "..." }` atau `{ "raw_text": "..." }` → ekstrak dengan LLM → simpan sebagai `draft`. |
| `PATCH` | `/api/v1/admin/competitions/:id` | Edit data lomba & ubah `status`. Transisi pertama ke `'published'` otomatis membuat antrean di `whatsapp_broadcasts` bila belum ada. |
| `GET` | `/api/v1/admin/jobs` | List loker dengan filter `status` (`draft`\|`published`\|`archived`), `platform`, `kind`, `q`, `cursor`, `limit`. |
| `PATCH` | `/api/v1/admin/jobs/:id` | Ubah status loker (`published` \| `archived`). |
| `GET` | `/api/v1/admin/broadcasts` | List antrean & riwayat `whatsapp_broadcasts` (filter `status`). |
| `POST` | `/api/v1/admin/broadcasts/:id/mark-sent` | Tandai pengiriman manual sudah terkirim (`status = 'sent'`, `sent_at = now()`, `sent_by = admin`). |
| `POST` | `/api/v1/admin/broadcasts/:id/retry` | Ubah baris `failed` kembali ke `queued` (setelah admin memastikan pesan belum terkirim ke grup). |
| `GET` | `/api/v1/admin/sources` | Status sumber crawler (`last_run_at`, `last_status`, `last_error`). |

---

## 3. Komunikasi `apps/api` ↔ `services/engine`

- **Asinkron melalui PostgreSQL bersama**: crawler terjadwal dan Bot WA di `services/engine` menulis ke `crawl_sources`, `crawl_seen_urls`, `jobs`, `competitions`, dan membaca/memperbarui `whatsapp_broadcasts`. Tidak diperlukan message broker atau Redis Streams.
- **On-demand sinkron (`POST /api/v1/admin/competitions/extract`)**: karena `apps/api` memakai **FastAPI (Python 3.12)** satu ekosistem dengan `services/engine`, endpoint ini memanggil fungsi ekstraktor Python secara langsung sebagai modul (tanpa HTTP internal bridge terpisah).

---

## 4. Rencana Ekstensi V2 (Belum Diaktifkan)

- `POST /api/v1/admin/students/import` — impor CSV/Excel resmi kampus ketika integrasi SIAKAD dibutuhkan.
- `PATCH /api/v1/admin/stakeholders/:id` — aktivasi/nonaktivasi akun pihak luar.
- Pembukaan fungsi `search_lecturers` dan `search_students` di dalam `POST /api/v1/chat` sesuai kontrak field di [arsitektur.md](arsitektur.md#5-kontrak-akses--proyeksi-field-per-role).

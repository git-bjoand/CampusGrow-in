# Arsitektur CampusGrow-in

## Struktur monorepo

Repositori memakai struktur folder sederhana tanpa orkestrator monorepo khusus.

| Path | Tanggung jawab |
| --- | --- |
| `apps/web` | UI Next.js: halaman utama `/chat` dan `/admin`; halaman sekunder `/`, `/login`, `/profile`. |
| `apps/api` | FastAPI internal untuk sesi, profil, chat, detail, administrasi, dan approval. |
| `services/engine` | Worker Python untuk crawler loker, crawler lomba, embedding, dan antrean pengumuman. |
| `db/migrations` | Migrasi PostgreSQL + pgvector, sumber schema tunggal. |
| `db/seeds` | Data sintetis untuk demo lokal. |
| `docs` | Spesifikasi proyek. |

API dan engine berbagi PostgreSQL. Engine berjalan sebagai worker terjadwal atau dipicu admin; antrean WhatsApp disimpan di database. Tidak diperlukan broker pesan atau microservice tambahan untuk MVP.

## Halaman dan pengalaman

`/chat` adalah pengalaman utama dan chat-first, sekaligus satu-satunya permukaan pencarian peluang. Hasil berupa kartu database untuk lomba, pekerjaan, mahasiswa, atau dosen; klik kartu membuka detail modal/drawer. Panel **Langkah Agen** dapat dibuka-tutup dan menampilkan urutan tool serta ringkasan langkah. `/admin` menjadi ruang kurasi lomba, crawler, pekerjaan, broadcast, sumber, dan stakeholder. `/`, `/login`, dan `/profile` adalah halaman sekunder. WhatsApp hanya media pengumuman satu arah, bukan kanal chat produk.

## Empat pilar agentic

1. **Beyond Text Generation**: jawaban disertai kartu terstruktur dari database dan tindakan nyata, seperti membuka detail atau meminta persetujuan perubahan profil.
2. **Tool Calling**: tool internal `search_competitions`, `search_jobs`, `analyze_skill_gap`, `search_lecturers`, `search_students`, dan `propose_profile_update`; engine juga memakai Search API dan gateway WhatsApp.
3. **Task Decomposition**: agen memecah permintaan menjadi langkah, misalnya baca profil → cari peluang → bandingkan skill gap → cari rekan/pembimbing. Alur crawler: search → filter → extract → confidence check → HITL gate.
4. **Confidence-Gated Human-in-the-Loop (dua approval gate)**:
   - **HITL #1 di `/admin`**: lomba dengan `ai_confidence >= 0.85`, eligibility valid, dan field wajib lengkap dipublikasikan otomatis lalu masuk antrean WA, kecuali `WA_REQUIRE_APPROVAL=true`. Nilai `0.50 <= ai_confidence < 0.85`, data ambigu, atau field belum lengkap menjadi `draft` dan menunggu admin dengan `ai_confidence` serta `eligibility_quote` terlihat. Admin dapat menyunting lalu Approve & Send WA atau Reject. Nilai `< 0.50` ditolak dan dicatat di `crawl_seen_urls`. Threshold dikonfigurasi oleh `AUTO_PUBLISH_THRESHOLD=0.85`.
   - **HITL #2 di `/chat`**: permintaan perubahan profil/privasi membuat `agent_pending_actions.status = 'pending'` dan kartu Approve/Reject. Baris `students` baru berubah setelah pemilik profil menyetujui.

## Privasi dan akses pencarian

`students.open_to_discovery` default `false` (Private). Jika false, mahasiswa tidak pernah muncul melalui `search_students` bagi siapa pun, termasuk mahasiswa, dosen, dan stakeholder. Jika true, pengguna student lain, lecturer, dan stakeholder aktif yang disetujui admin (`users.is_active = true`) dapat melihat `full_name`, `study_program`, `education_level`, `semester`, `interests`, `skills`, `experiences`, `portfolio_links`, `certificates`, dan `public_contact`. `password_hash`, email akun privat (kecuali dimasukkan sendiri ke `public_contact`), dan `nim` tidak pernah diekspos ke stakeholder eksternal. API menerapkan proyeksi field sebelum data diteruskan ke UI/LLM.

`lecturers.open_to_supervision` default `false`. Dosen dengan nilai `true` dapat ditemukan mahasiswa melalui `search_lecturers`. Hanya akun aktif yang dapat memakai fungsi pencarian.

## Aliran tingkat tinggi

```mermaid
flowchart LR
  sources["Sumber publik / Search API"] --> engine["services/engine"]
  engine --> db[("PostgreSQL + pgvector")]
  web["apps/web: /chat dan /admin"] <--> api["apps/api"]
  api <--> db
  engine --> db
  db --> wa["WhatsApp: pengumuman satu arah"]
```

Rincian crawler dan pengiriman ada di [crawler-dan-wa.md](crawler-dan-wa.md), schema di [database-schema.md](database-schema.md), serta endpoint di [api.md](api.md).

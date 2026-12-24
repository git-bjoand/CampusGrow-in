# Arsitektur CampusGrow-in

## Yang Dikunci (Fixed Contracts)

- Monorepo: `apps/web`, `apps/api`, `services/engine`, `db/migrations`, dan `db/seeds`.
- Sepuluh tabel inti dan relasinya mengikuti [database-schema.md](database-schema.md); endpoint mengikuti [api.md](api.md).
- Lima route UI: `/`, `/login`, `/chat`, `/profile`, dan `/admin`. `/chat` adalah pengalaman utama; `/admin` memuat empat tab operasional.
- Dua Approval Gate: HITL #1 untuk kurasi lomba sebelum publikasi/broadcast, HITL #2 untuk konfirmasi perubahan profil/privasi melalui chat dan `agent_pending_actions`.
- Privasi mahasiswa **Private-by-default** (`open_to_discovery = false`). Data hanya dapat ditemukan setelah pemilik membuka profil dan sesuai hak akses.

## Starter / Yang Dibebaskan untuk Tim

Gunakan pendekatan awal yang paling membantu, lalu ganti bila ada alasan yang lebih baik. Playwright dapat menjadi starter untuk eksplorasi crawler; model/framework LLM dan agent orchestration bebas dipilih. Mekanisme embedding dan ranking juga bebas selama konsisten dengan `EMBEDDING_MODEL`/`EMBEDDING_DIM` dan kontrak data. Cara merender hasil serta gateway WhatsApp dapat berkembang sesuai kebutuhan.

## Privasi dan Akses Pencarian

API memeriksa session, role, status akun, dan izin sebelum tool mencari atau memproyeksikan field. Profil mahasiswa dengan `open_to_discovery = false` tidak pernah muncul kepada siapa pun, termasuk admin melalui tool pencarian. Pencarian pembimbing hanya mengembalikan dosen dengan `open_to_supervision = true`.

| Role | Tool/izin pencarian | Proyeksi ringkas |
| --- | --- | --- |
| `student` | Peluang, skill-gap, dosen terbuka untuk supervisi, mahasiswa opt-in | Peluang yang dapat ditampilkan; hasil dosen hanya yang `open_to_supervision=true`; mahasiswa hanya `open_to_discovery=true`, dengan field profil publik yang diizinkan. |
| `lecturer` | Peluang dan mahasiswa opt-in | Mahasiswa hanya `open_to_discovery=true`; field profil yang diizinkan untuk tujuan riset/proyek/lomba. |
| `stakeholder` | Pencarian kandidat hanya setelah `users.is_active = true` (persetujuan admin) | Hanya mahasiswa `open_to_discovery=true`; skill, pengalaman, tautan/sertifikat dan `public_contact` sesuai izin. |
| `admin_cdc` | Tool operasional admin; pencarian kandidat tetap menghormati privasi | Data operasional yang diperlukan; profil Private tidak menjadi hasil pencarian. |

## 4 Pilar Agentic (Ringkas)

| Pilar | Wujud di CampusGrow-in |
| --- | --- |
| **Beyond Text Generation** | Chat memberi hasil terstruktur dari database dan mendukung tindakan produk, bukan hanya teks. |
| **Tool Calling** | Agen menggunakan kemampuan pencarian peluang/talenta, analisis skill-gap, dan usulan perubahan profil. |
| **Task Decomposition** | Permintaan dipecah menjadi langkah seperti memahami tujuan, mencari kandidat, lalu membandingkan kebutuhan dan profil. |
| **Confidence-Gated HITL** | Keyakinan dan kelengkapan data menentukan publikasi otomatis atau peninjauan manusia; perubahan profil juga meminta persetujuan pemilik. |

## Aliran Tingkat Tinggi

```mermaid
flowchart TB
    loker["Platform Loker"] --> crawler_loker["Crawler Loker"]
    lomba["Google Search dan Website Lomba"] --> crawler_lomba["AI Crawler Lomba"]
    profil["Data Profil Mahasiswa dan Dosen"] --> db[("PostgreSQL + pgvector")]
    crawler_loker --> db
    crawler_lomba --> db
    db --> chat["AI Chat"]
    db --> bot["Bot WhatsApp"]
    chat --> mhs["Mahasiswa"]
    chat --> dosen["Dosen"]
    chat --> stakeholder["Stakeholder"]
    bot --> wagrup["Grup Pengumuman Lomba"]
```

Rincian starter crawler dan pengumuman ada di [crawler-dan-wa.md](crawler-dan-wa.md).

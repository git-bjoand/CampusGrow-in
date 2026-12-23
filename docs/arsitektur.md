# Arsitektur Sistem: Campus Talent Intelligence

## 1. Satu aplikasi untuk satu kampus

Satu backend web dan satu PostgreSQL + pgvector. Scheduler menjalankan tiga tugas terpisah dari chat: crawler loker, crawler lomba dan bot WhatsApp. Nama kampus, alias, zona waktu, sumber loker dan grup tujuan cukup di konfigurasi. Tidak perlu microservices, broker, vector database terpisah atau orkestrator agen.

## 2. Aliran data

```mermaid
flowchart LR
    jobs["Portal loker / feed / API yang diizinkan"] --> jobworker["Crawler loker"]
    search["Google Search / situs penyelenggara"] --> compworker["Crawler lomba"]
    jobworker --> db[("PostgreSQL + pgvector")]
    compworker --> db
    profile["Profil mahasiswa dan dosen"] --> db
    user["Mahasiswa / dosen / stakeholder"] <--> chat["AI Chat"]
    chat <--> retrieval["Fungsi pencarian baca"]
    retrieval --> db
    db --> announce["Bot: template dan catat pengiriman"]
    announce --> wa["Grup WhatsApp satu arah"]
```

## 3. Pekerjaan background

- Crawler loker: ambil listing lintas bidang dari sumber yang diizinkan, cek keterkinian, upsert ke `jobs`. Parsing deterministik, bukan AI Agent.
- Crawler lomba: cari kandidat lewat Google Search dengan jalur akses yang diizinkan, buka sumber penyelenggara yang relevan, baca konten utama dan simpan ke `competitions`. AI dapat membantu menyusun kueri atau mengekstrak tanggal dan syarat; batasi hasil dan halaman yang diperiksa per jadwal. Simpan ringkasan, bukan HTML atau PDF utuh. Kedua crawler tidak membaca profil pengguna.
- Bot WhatsApp: query lomba yang masih buka dan layak untuk kampus, render dari `competitions`, lalu kirim atau tampilkan template untuk pengiriman manual. `broadcasts` hanya mencatat pengiriman; tidak mengubah hasil pencarian lomba.

Kegagalan crawler tidak menghentikan chat. Worker hanya mengambil sumber publik yang diizinkan; batasi redirect, ukuran, waktu dan akses jaringan privat. Teks dari web/PDF adalah data, bukan instruksi tool. Tidak perlu mengikuti semua tautan dari hasil pencarian.

## 4. AI Chat hanya baca database

Backend memetakan pertanyaan ke `search_jobs`, `search_competitions`, `search_lecturers` atau `search_students`. Role dan identitas berasal dari session. Fungsi menjalankan query yang disiapkan backend; model tidak mendapat browser, akses crawler, SQL bebas, pengiriman pesan atau tool tulis.

SQL memeriksa waktu, status, syarat yang diketahui dan izin akses. Embedding mendukung pencarian makna pada ringkasan. Profil menaikkan relevansi rekomendasi, bukan membatasi eksplorasi bidang lain. Pertanyaan eksplisit memakai topik yang diminta; daftar umum cukup diurutkan dengan SQL. Mulai dengan exact cosine, tanpa bobot buatan atau index HNSW. Buat ulang embedding hanya saat teks sumber berubah, dan jangan pakai vektor lama untuk teks baru.

Backend membentuk daftar dari hasil query. AI hanya menafsirkan pertanyaan dan menjelaskan hasil, termasuk jika kosong. Untuk talenta, saring izin dan field sebelum hasil masuk ke model. Stakeholder yang disetujui hanya menerima ringkasan opt-in dan jalur kontak resmi CDC. Catat akses sensitif seperlunya tanpa menyimpan profil mentah di log; batasi pencarian massal dan periksa izin lagi jika hasil lama diminta. Histori chat persisten tidak wajib.

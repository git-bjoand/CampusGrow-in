# PRD: Campus Talent Intelligence

> Status: rancangan pilot satu kampus. Scope mengacu pada [blueprint](../blueprint_produk_campus_talent_opportunity_intelligence_1.md).

## 1. Tujuan produk

Mempermudah mahasiswa menemukan peluang nyata untuk mengembangkan pengalaman dan karier, membantu dosen menemukan peluang dan rekan kolaborasi, serta membantu pihak luar menemukan talenta kampus. Kampus mengelola layanan sebagai bagian dari pembinaan mahasiswa dan pusat karier.

Dua keluaran utama: AI Chat di aplikasi web dan Live Announcement lomba pada grup WhatsApp resmi. Chat menghasilkan daftar peluang/talenta, bukan hanya jawaban teks; WhatsApp hanya mengirim pemberitahuan.

## 2. Pengguna dan akses

| Role | Kebutuhan |
| --- | --- |
| `student` | Rekomendasi personal dan pencarian bebas lomba, magang, loker; menemukan dosen/rekan yang terbuka untuk kolaborasi. |
| `lecturer` | Rekomendasi dan eksplorasi peluang berdasarkan bidang sendiri; pencarian mahasiswa untuk riset, proyek dan lomba. |
| `stakeholder` | Menjelaskan kebutuhan talenta dan melihat ringkasan kandidat yang bersedia ditemukan. Pencarian aktif setelah akun disetujui kampus; tindak lanjut melalui CDC. |
| `admin_cdc` | Mengimpor data resmi, menyetujui akses stakeholder, memperbaiki/menonaktifkan peluang dan memantau pengiriman. |

Publik tanpa akun dapat mengetahui layanan dan mengajukan akses stakeholder, bukan menjelajahi database mahasiswa. Kampus memutuskan siapa yang berhak memakai data internal; akun internal tidak memberi hak membaca seluruh data akademik.

## 3. Kebutuhan pilot dan acceptance criteria

| ID | Kebutuhan | Kriteria penerimaan |
| --- | --- | --- |
| FR-01 | Identitas resmi dan profil mandiri | Impor CSV/Excel mahasiswa/dosen memperbarui identitas resmi tanpa menimpa profil mandiri. Pengguna tidak dapat mengubah identitas resmi sendiri. |
| FR-02 | Ingestion loker/magang | Crawler mengambil listing lintas bidang dari sumber yang diizinkan secara berkala, tanpa AI Agent atau profil pengguna. Data usang/tutup tidak muncul. |
| FR-03 | Ingestion lomba selektif | Worker menemukan calon lomba lewat Google Search dan situs penyelenggara, mengekstrak bagian penting, serta menyimpan lomba yang masih relevan dan bisa diikuti mahasiswa kampus. Syarat kampus ambigu tidak dipublikasikan otomatis. |
| FR-04 | Personalisasi tanpa mengunci bidang | Rekomendasi awal mengutamakan profil. Pencarian eksplisit lintas bidang mengikuti pertanyaan pengguna; tersedia pilihan semua bidang/tanpa personalisasi dan urutan terbaru/deadline. Profil kosong tetap mendapat hasil. |
| FR-05 | Chat berbasis database | Chat hanya menggunakan data tersimpan melalui fungsi pencarian baca. Daftar hasil memiliki judul/profil ringkas, alasan berbasis data, deadline bila tersedia dan tautan asli. Jika tidak ada hasil, AI tidak browsing atau mengarang. |
| FR-06 | Kelayakan | Hasil rekomendasi tidak memasukkan peluang kedaluwarsa atau lomba yang tidak dapat diikuti mahasiswa kampus ini. Syarat pribadi yang diketahui tidak terpenuhi disaring dari daftar rekomendasi; syarat yang belum bisa dipastikan dijelaskan, bukan dijanjikan lolos. |
| FR-07 | Pencarian talenta internal | Dosen mencari mahasiswa berdasarkan kebutuhan dan mahasiswa mencari rekan/dosen berdasarkan topik. Hanya profil dengan izin yang sesuai muncul; tidak ada skor akademik rekaan atau keputusan seleksi otomatis. |
| FR-08 | Pencarian talenta eksternal | Akun yang belum disetujui ditolak backend. Kandidat harus memberi izin tampil eksternal; API dan LLM hanya menerima ringkasan aman. Tindak lanjut melalui kontak resmi CDC di luar aplikasi. |
| FR-10 | Live Announcement satu arah | Lomba aktif yang memenuhi syarat kampus dan sedang buka dapat diumumkan tanpa approval per pesan. Template dirender dari tabel lomba. Catat pengiriman untuk mencegah duplikasi. Tidak menerima chat grup atau memakai LLM. Jika integrasi grup belum tersedia, pengelola memakai template tersebut secara manual. |
| FR-11 | Kurasi pengecualian | Admin dapat memperbaiki informasi yang meragukan dan menonaktifkan peluang yang salah. Tidak perlu workflow laporan pengguna atau approval seluruh hasil crawler. |
| FR-12 | Hak akses dan audit | Identitas berasal dari session server, tool dibatasi role, dan pencarian serta perubahan sensitif tercatat tanpa menyimpan PII berlebihan. |

## 4. Perilaku rekomendasi

- Pertanyaan seperti "lomba apa yang cocok buat saya?" menggunakan profil sebagai konteks pencarian. Profil berisi minat yang dapat diubah, skill dan pengalaman; riwayat partisipasi bukan batas permanen.
- Pertanyaan seperti "cari lomba bisnis" menggunakan maksud pertanyaan sebagai prioritas. Jangan menambahkan filter bidang AI/game hanya karena profil pengguna.
- Daftar umum tidak bergantung pada kemiripan embedding; pengguna dapat melihat peluang aktif lintas bidang dengan pagination. Minat dan kemiripan semantik merupakan sinyal ranking, bukan syarat kelayakan.
- Untuk loker, pengalaman/jenjang dapat membantu ranking dan menjelaskan kesenjangan kemampuan. Tidak ada asumsi semester minimum atau larangan jabatan senior yang dibuat aplikasi tanpa dasar listing. Untuk lomba, syarat penyelenggara seperti kampus, jenjang atau semester adalah batas nyata jika diketahui.
- AI tidak menjamin penerimaan, kemenangan atau kecocokan persentase. Tampilkan alasan sederhana yang dapat diperiksa dari profil dan sumber.

## 5. Tanggung jawab dan prasyarat kampus

- Tunjuk pemilik operasional (CDC/kemahasiswaan), pengelola data, kurator peluang serta penanggung jawab WhatsApp.
- Sediakan data SIAKAD yang memang dibutuhkan, metode login resmi, daftar nama/alias kampus dan kebijakan pembukaan data kepada pihak luar.
- Sediakan grup pengumuman dan akses sumber yang sah, termasuk jalur Google Search yang diizinkan. Uji kemampuan integrasi pengiriman ke grup pada akun kampus sebelum otomatisasi.
- Tetapkan anggaran LLM/embedding, kebijakan retensi dan penghapusan data, serta jadwal kurasi. Data privat tidak dikirim ke penyedia model tanpa persetujuan dan pengaturan pemrosesan yang sesuai.

## 6. Evaluasi pilot

Uji dengan sampel peluang dan profil nyata yang diizinkan: apakah hasil masih aktif, sesuai pertanyaan, tidak mengunci bidang, dan apakah pengumuman terkirim tanpa duplikat. Pantau biaya model dan kesehatan crawler lewat log biasa. Tidak perlu dashboard metrik khusus.

## 7. Scope lanjutan dan yang dikeluarkan

- Di luar scope: parsing CV, verifikasi sertifikat, guidebook RAG per halaman, multi-campus SaaS, taxonomy skill, scoring berbobot, cache ranking, histori rekrutmen, inbox undangan, manajemen tim/proyek/bimbingan, laporan pengguna terstruktur, analitik khusus dan approval tiap broadcast.
- Tetap ada pencarian rekan sesuai role, dosen dan talenta. Pendaftaran, komunikasi dan kegiatan lanjutan terjadi di sumber resmi atau di luar platform. Crawler lomba boleh memakai AI untuk pemilihan kandidat sumber dan ekstraksi dengan batas pencarian, bukan agen yang menjelajah web tanpa batas.

## 8. Risiko yang harus diterima atau dikurangi

| Risiko | Mitigasi |
| --- | --- |
| LinkedIn, Jobstreet dan portal lain membatasi akses | Gunakan API/feed/izin yang sesuai jika tersedia, halaman karier resmi atau sumber alternatif. Jangan mengakali login, CAPTCHA atau rate limit. Tidak menjanjikan semua listing dari setiap platform. |
| Tanggal atau syarat lomba tidak jelas | Filter murah lebih dulu, verifikasi sumber resmi, tahan kasus ambigu untuk kurasi. HTTP 200 bukan bukti pendaftaran masih buka. |
| Profil kurang lengkap atau salah | Pencarian umum tetap bekerja; pengalaman mandiri tidak dianggap sudah terverifikasi. Jangan menilai kemampuan dari nama prodi saja. |
| Bias personalisasi | Pertanyaan pengguna mengalahkan minat historis; tersedia daftar tanpa personalisasi dan pencarian lintas bidang. |
| WhatsApp tidak mendukung pengiriman ke grup tujuan | Uji kemampuan akun/integrasi sebelum otomatisasi, gunakan pengiriman manual sebagai jalur pilot; jangan bergantung pada konektor tidak resmi. |
| Kebocoran atau penyalahgunaan data talenta | Izin opt-in per penggunaan, verifikasi akun luar, redaksi sebelum retrieval ke LLM, rate limit, audit dan pencabutan akses; terapkan kebijakan UU PDP kampus. |
| Biaya dan beban kurator | Batasi sumber, frekuensi dan ukuran dokumen menurut kebutuhan; lakukan ekstraksi/embedding ulang hanya saat konten berubah; ukur sebelum memperluas. |

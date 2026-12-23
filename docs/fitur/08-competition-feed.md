# 08: Rekomendasi dan eksplorasi lomba

| Permintaan | Perilaku |
| --- | --- |
| "Lomba apa yang cocok buat saya?" | Minat, pengalaman dan skill membantu ranking. Profil AI, ML dan game dev mendapat hasil terkait di atas jika tersedia. |
| "Cari lomba bisnis" | Gunakan tema bisnis sebagai query, tanpa membatasi hasil dengan profil lama. |
| "Tampilkan semua lomba, deadline terdekat" | Daftar lintas bidang berbasis metadata, dengan pagination, tanpa ambang kemiripan atau profil wajib. |

Query `competitions` hanya mengembalikan lomba aktif, masih buka dan bisa diikuti oleh setidaknya sebagian mahasiswa kampus. Jika syarat pribadi yang eksplisit diketahui tidak terpenuhi, jangan masukkan ke rekomendasi siap diikuti. Jika masih perlu diperiksa, tampilkan syarat dan tautan aslinya, tanpa mengklaim mahasiswa pasti lolos. Minat, riwayat dan prodi bukan filter bidang.

Tampilkan nama lomba, syarat utama, deadline, tautan daftar dan alasan rekomendasi jika ada. Profil kosong tetap mendapat daftar umum.

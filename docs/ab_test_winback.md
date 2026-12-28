# Rencana A/B Test: Kampanye Win-Back User Berisiko Churn

Dokumen ini merancang eksperimen untuk membuktikan apakah kampanye win-back benar-benar membuat user berisiko
tinggi kembali bertransaksi. Daftar user berisiko diambil dari model churn (`notebooks/churn_model.ipynb`),
dan angka-angka di bawah dihitung dengan `scripts/ab_test_plan.py`.

## 1. Latar belakang

Model churn menandai **301 user aktif berisiko tinggi** per 31 Des 2025 (probabilitas churn >= 0,6).
Tanpa intervensi, hanya sekitar **9,1%** dari user dengan risiko setinggi ini yang bertransaksi lagi dalam 30 hari
(dihitung dari prediksi out-of-fold pada periode Sep 2025).

Tim CRM ingin memberi voucher, tapi voucher ada biayanya. Tanpa grup kontrol, kita tidak bisa membedakan
user yang kembali *karena* voucher dengan user yang memang akan kembali sendiri.

## 2. Hipotesis

- **H0:** persentase user berisiko tinggi yang bertransaksi dalam 30 hari **sama** antara grup yang menerima kampanye dan yang tidak.
- **H1:** persentasenya **berbeda** (diharapkan lebih tinggi pada grup kampanye).

## 3. Desain

| Komponen | Keterangan |
|---|---|
| Populasi | User aktif dengan skor churn >= 0,6 (hasil scoring mingguan) |
| Unit randomisasi | User |
| Pembagian | 50% treatment, 50% kontrol, distratifikasi per channel akuisisi supaya komposisinya seimbang |
| Treatment | Push notification + cashback 20% (maks. Rp20.000) untuk 1 transaksi di **kategori favorit** user, berlaku 14 hari |
| Kontrol | Tidak menerima kampanye apa pun (komunikasi rutin tetap jalan) |
| Durasi pengamatan | 30 hari sejak user masuk eksperimen |

## 4. Metrik

**Metrik utama**
- % user yang melakukan minimal 1 transaksi sukses dalam 30 hari

**Metrik pendukung**
- GMV per user selama 30 hari
- Jumlah transaksi per user
- % user yang masih aktif di hari ke-60 (apakah efeknya bertahan setelah voucher habis)

**Guardrail (tidak boleh memburuk)**
- Biaya cashback per user yang kembali bertransaksi
- Tingkat opt-out / matikan notifikasi
- Failure rate transaksi

## 5. Jumlah sampel

Dengan alpha 5% (two-sided) dan power 80%, baseline 9,1%:

| Target kenaikan | Menjadi | Sampel per grup | Total user |
|---|---|---:|---:|
| +5 poin | 14,1% | 643 | 1.286 |
| +8 poin | 17,1% | 278 | 556 |
| **+10 poin** | **19,1%** | **189** | **378** |
| +15 poin | 24,1% | 96 | 192 |

**Masalahnya:** user berisiko tinggi yang tersedia sekarang baru 301. Jumlah ini hanya cukup untuk mendeteksi
kenaikan yang besar (+15 poin). Kalau efek kampanye ternyata lebih kecil, test akan berakhir "tidak signifikan"
padahal kampanyenya mungkin berhasil.

**Rekomendasi:** pakai target **+10 poin (378 user)** dan kumpulkan peserta secara bertahap dari scoring mingguan.
Setiap minggu, user yang baru masuk kategori risiko tinggi langsung diacak ke treatment atau kontrol, sampai
total peserta mencapai 378. Analisis baru dilakukan setelah semua peserta melewati 30 hari pengamatan.
Hasil tidak diintip di tengah jalan untuk mengambil keputusan, karena itu memperbesar peluang kesimpulan palsu.

## 6. Analisis

1. Cek *sample ratio mismatch*: pembagian 50/50 dan komposisi channel antar grup harus seimbang.
2. Uji dua proporsi (z-test) untuk metrik utama, laporkan selisih beserta interval kepercayaan 95%.
3. Uji Mann-Whitney untuk GMV per user, karena distribusinya miring (banyak nol, sedikit yang besar).
4. Hitung **ROI kampanye**:

   ```
   tambahan user kembali = (rate treatment - rate kontrol) x jumlah user treatment
   tambahan GMV          = GMV treatment - GMV kontrol (per user) x jumlah user treatment
   ROI                   = (tambahan GMV x take rate - total cashback) / total cashback
   ```

## 7. Kriteria keputusan

| Hasil | Keputusan |
|---|---|
| Metrik utama naik signifikan, ROI positif, guardrail aman | Jalankan kampanye ke seluruh user berisiko tinggi |
| Naik signifikan tapi ROI negatif | Uji ulang dengan nilai cashback lebih kecil |
| Tidak signifikan | Jangan diluncurkan; coba bentuk intervensi lain (mis. notifikasi tanpa voucher, kategori berbeda) |
| Guardrail memburuk | Hentikan dan evaluasi |

## 8. Risiko & catatan

- **Novelty effect:** user bisa kembali hanya selama voucher berlaku. Karena itu retensi hari ke-60 ikut dipantau.
- **Kontaminasi:** user di grup kontrol mungkin tetap terpapar promo umum. Promo umum harus sama untuk kedua grup.
- **Model drift:** skor risiko dihitung dengan model yang dilatih pada data s.d. Sep 2025. Kalau dipakai lebih dari beberapa bulan, model perlu dilatih ulang.

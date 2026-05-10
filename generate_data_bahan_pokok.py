"""
=============================================================
GENERATOR DATA SIMULASI BAHAN POKOK INDONESIA
=============================================================
Deskripsi:
    Script ini membuat dataset simulasi penjualan bahan pokok
    Indonesia berdasarkan pola musiman nyata:
    - Lonjakan Idul Fitri (bulan Ramadan - Lebaran)
    - Lonjakan Natal & Tahun Baru (Desember)
    - Musim hujan (Oktober - Maret) mempengaruhi distribusi
    
Sumber Referensi Data Asli:
    - BPS Indeks Penjualan Riil: https://www.bps.go.id
    - Bank Indonesia IPR: https://www.bi.go.id
    - Kaggle Indonesian E-Commerce: https://www.kaggle.com/datasets/laotse/credit-risk-dataset
    
Cara Jalankan:
    python generate_data.py
    
Output:
    data_bahan_pokok_indonesia.csv
=============================================================
"""

import pandas as pd
import numpy as np
import os
from datetime import datetime, timedelta
import random

# Set seed untuk reproduksibilitas
np.random.seed(42)
random.seed(42)

# -----------------------------------------------
# 1. DEFINISI PARAMETER DATASET
# -----------------------------------------------

# Rentang waktu: Januari 2015 - Desember 2024 (10 tahun)
TANGGAL_MULAI = "2015-01-01"
TANGGAL_SELESAI = "2024-12-31"

# Kategori bahan pokok Indonesia
KATEGORI_BARANG = ["Beras", "Minyak Goreng", "Gula Pasir", "Telur Ayam", "Mie Instan"]

# Harga dasar per satuan (Rupiah) - berdasarkan data BPS 2023
HARGA_DASAR = {
    "Beras":        13500,   # per kg
    "Minyak Goreng": 18000,  # per liter
    "Gula Pasir":   14500,   # per kg
    "Telur Ayam":   29000,   # per kg
    "Mie Instan":    3500,   # per bungkus
}

# Volume penjualan dasar per bulan (satuan/unit)
VOLUME_DASAR = {
    "Beras":        8500,   # kg/bulan
    "Minyak Goreng": 4200,  # liter/bulan
    "Gula Pasir":   3800,   # kg/bulan
    "Telur Ayam":   6200,   # kg/bulan
    "Mie Instan":  15000,   # bungkus/bulan
}

# -----------------------------------------------
# 2. FUNGSI PENANDA HARI RAYA INDONESIA
# -----------------------------------------------

def get_hari_raya_multiplier(tanggal):
    """
    Mengembalikan faktor pengali permintaan berdasarkan kalender
    hari raya/event Indonesia.
    
    Idul Fitri (pergeseran setiap tahun ~11 hari lebih awal):
    - 2020: 24 Mei, 2021: 13 Mei, 2022: 2 Mei, 2023: 22 Apr, 2024: 10 Apr
    
    Returns:
        float: multiplier (1.0 = normal, >1 = lonjakan permintaan)
    """
    bulan = tanggal.month
    tahun = tanggal.year
    
    # Tanggal Idul Fitri per tahun (H-30 s/d H+7 = periode Ramadan-Lebaran)
    idul_fitri = {
        2015: datetime(2015, 7, 17),
        2016: datetime(2016, 7, 6),
        2017: datetime(2017, 6, 25),
        2018: datetime(2018, 6, 15),
        2019: datetime(2019, 6, 5),
        2020: datetime(2020, 5, 24),
        2021: datetime(2021, 5, 13),
        2022: datetime(2022, 5, 2),
        2023: datetime(2023, 4, 22),
        2024: datetime(2024, 4, 10),
    }
    
    multiplier = 1.0
    
    # Cek periode Ramadan-Lebaran (H-30 sampai H+7)
    if tahun in idul_fitri:
        fitri = idul_fitri[tahun]
        delta = (tanggal - fitri).days
        if -30 <= delta <= 7:
            # Puncak lonjakan H-7 sampai H+3
            if -7 <= delta <= 3:
                multiplier += 0.85  # Lonjakan 85%
            else:
                multiplier += 0.45  # Lonjakan 45% periode Ramadan awal
    
    # Natal dan Tahun Baru (1 - 31 Desember)
    if bulan == 12:
        multiplier += 0.30
        
    # Tahun Baru (1-7 Januari)
    if bulan == 1 and tanggal.day <= 7:
        multiplier += 0.20
    
    # Musim hujan: mempersulit distribusi → stok menumpuk di kota, langka di daerah
    # Efek musim hujan pada distribusi (Oktober - Maret)
    if bulan in [10, 11, 12, 1, 2, 3]:
        multiplier *= 1.05  # Permintaan sedikit naik karena hambatan distribusi
    
    return multiplier


def get_harga_inflasi(harga_dasar, tanggal, kategori):
    """
    Simulasikan kenaikan harga berdasarkan:
    - Inflasi umum Indonesia ~4% per tahun
    - Shock harga: krisis minyak goreng 2022
    """
    tahun_delta = (tanggal.year - 2020) + (tanggal.month - 1) / 12
    
    # Inflasi dasar 4% per tahun (dihitung dari 2015)
    harga = harga_dasar * (1.04 ** tahun_delta)
    
    # Shock khusus: krisis minyak goreng Februari-Juni 2022
    if kategori == "Minyak Goreng":
        if tanggal.year == 2022 and 2 <= tanggal.month <= 6:
            harga *= 1.65  # Lonjakan harga 65% saat krisis
        elif tanggal.year == 2022 and 7 <= tanggal.month <= 12:
            harga *= 1.30  # Masih tinggi pasca-krisis
    
    # Shock harga beras September-Desember 2023 (kemarau panjang El Nino)
    if kategori == "Beras":
        if tanggal.year == 2023 and tanggal.month >= 8:
            harga *= 1.20
        if tanggal.year == 2024 and tanggal.month <= 4:
            harga *= 1.18
    
    # Tambahkan noise acak ±3%
    harga *= np.random.uniform(0.97, 1.03)
    
    return round(harga)


# -----------------------------------------------
# 3. GENERATE DATASET UTAMA
# -----------------------------------------------

def generate_dataset():
    """
    Menghasilkan dataset bulanan penjualan bahan pokok Indonesia
    dengan mempertimbangkan:
    - Tren musiman (hari raya, musim hujan)
    - Inflasi dan shock harga historis
    - Noise acak yang realistis
    """
    print("=" * 60)
    print("GENERATOR DATA BAHAN POKOK INDONESIA")
    print("Periode: 2015-01-01 s/d 2024-12-31")
    print("=" * 60)
    
    # Buat range tanggal bulanan (awal bulan)
    tanggal_range = pd.date_range(
        start=TANGGAL_MULAI, 
        end=TANGGAL_SELESAI, 
        freq="MS"  # Month Start
    )
    
    semua_data = []
    
    for kategori in KATEGORI_BARANG:
        print(f"\nMembuat data untuk: {kategori}")
        
        volume_dasar = VOLUME_DASAR[kategori]
        harga_dasar  = HARGA_DASAR[kategori]
        
        for tanggal in tanggal_range:
            # Hitung multiplier hari raya + musiman
            multiplier = get_hari_raya_multiplier(tanggal)
            
            # Tren pertumbuhan tahunan 3-5%
            tahun_delta = (tanggal.year - 2015) + (tanggal.month - 1) / 12
            tren_growth = 1.035 ** tahun_delta
            
            # Volume penjualan dengan noise
            noise_vol = np.random.uniform(0.92, 1.08)
            volume = int(volume_dasar * multiplier * tren_growth * noise_vol)
            
            # Harga dengan inflasi dan shock
            harga = get_harga_inflasi(harga_dasar, tanggal, kategori)
            
            # Label event hari raya
            fitri_years = {
                2015: datetime(2015, 7, 17), 2016: datetime(2016, 7, 6),
                2017: datetime(2017, 6, 25), 2018: datetime(2018, 6, 15),
                2019: datetime(2019, 6, 5),  2020: datetime(2020, 5, 24),
                2021: datetime(2021, 5, 13), 2022: datetime(2022, 5, 2),
                2023: datetime(2023, 4, 22), 2024: datetime(2024, 4, 10),
            }
            event = "Normal"
            if tanggal.year in fitri_years:
                delta = (tanggal - fitri_years[tanggal.year]).days
                if -30 <= delta <= 7:
                    event = "Ramadan-Idul Fitri"
            if tanggal.month == 12:
                event = "Natal-Tahun Baru" if event == "Normal" else event
            if tanggal.month in [10, 11, 12, 1, 2, 3]:
                musim = "Musim Hujan"
            else:
                musim = "Musim Kemarau"
            
            semua_data.append({
                "tanggal":          tanggal.strftime("%Y-%m-%d"),
                "tahun":            tanggal.year,
                "bulan":            tanggal.month,
                "nama_bulan":       tanggal.strftime("%B"),
                "kategori_barang":  kategori,
                "volume_penjualan": volume,
                "harga_satuan":     harga,
                "total_penjualan":  volume * harga,
                "event_hari_raya":  event,
                "musim":            musim,
                "multiplier_demand": round(multiplier, 3),
            })
    
    df = pd.DataFrame(semua_data)
    df["tanggal"] = pd.to_datetime(df["tanggal"])
    df = df.sort_values(["kategori_barang", "tanggal"]).reset_index(drop=True)
    
    # Simpan ke CSV
    os.makedirs("datasets", exist_ok=True)
    output_path = "datasets/data_bahan_pokok_indonesia.csv"
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    
    print(f"\n{'='*60}")
    print(f"Dataset berhasil dibuat!")
    print(f"Total baris: {len(df):,}")
    print(f"Kategori  : {df['kategori_barang'].unique().tolist()}")
    print(f"Periode   : {df['tanggal'].min()} s/d {df['tanggal'].max()}")
    print(f"File      : {output_path}")
    print(f"{'='*60}")
    
    # Tampilkan statistik ringkas
    print("\nStatistik Volume Penjualan per Kategori:")
    print(df.groupby("kategori_barang")["volume_penjualan"].describe().round(0))
    
    return df


if __name__ == "__main__":
    df = generate_dataset()
    print("\nContoh 10 baris pertama:")
    print(df.head(10).to_string())

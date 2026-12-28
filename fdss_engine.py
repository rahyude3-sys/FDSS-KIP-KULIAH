
import itertools
import numpy as np
import pandas as pd


# =========================================================
# FUNGSI MEMBERSHIP FUZZY
# =========================================================

def triangular_mf(x, a, b, c):
    x = np.asarray(x, dtype=float)
    kiri = np.clip((x - a) / (b - a), 0, 1)
    kanan = np.clip((c - x) / (c - b), 0, 1)
    hasil = np.minimum(kiri, kanan)
    return float(hasil) if hasil.ndim == 0 else hasil


def trapezoidal_mf(x, a, b, c, d):
    x = np.asarray(x, dtype=float)
    kiri = np.clip((x - a) / (b - a), 0, 1)
    kanan = np.clip((d - x) / (d - c), 0, 1)
    hasil = np.minimum(kiri, kanan)
    return float(hasil) if hasil.ndim == 0 else hasil



# =========================================================
# PENILAIAN C1: ADMINISTRASI DAN DESIL DTSEN
# =========================================================

def hitung_c1(row, cfg):
    bobot = cfg["bobot_khusus"]

    aktif = str(row.get("Aktif DTSEN", "")).strip().lower() == "aktif"

    kip = str(row.get("No. KIP", "")).strip() in [
        "-", "", "Tidak Diketahui", "nan"
    ]
    kks = str(row.get("No. KKS", "")).strip() in [
        "-", "", "Tidak Diketahui", "nan"
    ]

    desil_text = str(row.get("Desil DTSEN", ""))

    angka = pd.to_numeric(
        pd.Series([desil_text]).str.extract(r"(\d+)")[0],
        errors="coerce"
    ).iloc[0]

    desil = int(angka) if pd.notna(angka) else 0

    faktor_kartu = cfg.get("faktor_bobot_kartu", 1.0)

    skor_dtsen = bobot["aktif_dtsen"] if aktif else 0
    skor_kip = bobot["no_kip"] * faktor_kartu if kip else 0
    skor_kks = bobot["no_kks"] * faktor_kartu if kks else 0
    skor_desil = bobot["desil"].get(str(desil), 0)

    skor = skor_dtsen + skor_kip + skor_kks + skor_desil
    indeks = skor / 450

    return {
        "Skor_DTSEN": skor_dtsen,
        "Skor_KIP": skor_kip,
        "Skor_KKS": skor_kks,
        "Skor_Desil": skor_desil,
        "Skor_C1": skor,
        "Indeks_C1": indeks,
        "Angka_Desil": desil,
        "Flag_Gugur": 5 <= desil <= 10
    }


# =========================================================
# PENILAIAN C2: 
# =========================================================

def nilai_pekerjaan(nilai):
    nilai = str(nilai).lower().strip()

    if nilai in ["belum / tidak bekerja", "ibu rumah tangga"]:
        return 100
    elif nilai in [
        "buruh harian lepas",
        "buruh tani / perkebunan",
        "pembantu rumah tangga"
    ]:
        return 90
    elif nilai in [
        "tukang batu", "tukang kayu", "tukang jahit",
        "petani / pekebun", "sopir", "mekanik"
    ]:
        return 75
    elif nilai in ["pedagang", "penata rias", "karyawan honorer"]:
        return 60
    elif nilai in ["guru", "bidan", "karyawan swasta"]:
        return 40
    elif nilai == "pensiunan":
        return 60

    return 50

def hitung_c2(row, cfg=None):
    pekerjaan_ayah = nilai_pekerjaan(row["Pekerjaan Ayah"])
    pekerjaan_ibu = nilai_pekerjaan(row["Pekerjaan Ibu"])

    penghasilan_ayah = nilai_penghasilan(row["Penghasilan Ayah"])
    penghasilan_ibu = nilai_penghasilan(row["Penghasilan Ibu"])

    skor_pekerjaan = (pekerjaan_ayah + pekerjaan_ibu) / 2
    skor_penghasilan = (penghasilan_ayah + penghasilan_ibu) / 2

    faktor_ekonomi = (
        cfg.get("faktor_bobot_ekonomi", 1.0)
        if cfg else 1.0
    )

    skor_dasar = (skor_pekerjaan + skor_penghasilan) / 2
    skor = min(100, skor_dasar * faktor_ekonomi)

    return {
        "Skor_Pekerjaan_Ayah": pekerjaan_ayah,
        "Skor_Pekerjaan_Ibu": pekerjaan_ibu,
        "Skor_Penghasilan_Ayah": penghasilan_ayah,
        "Skor_Penghasilan_Ibu": penghasilan_ibu,
        "Skor_Pekerjaan": skor_pekerjaan,
        "Skor_Penghasilan": skor_penghasilan,
        "Skor_C2": skor,
        "Indeks_C2": skor / 100
    }

def nilai_penghasilan(nilai):
    nilai = str(nilai).lower().strip()

    if "tidak berpenghasilan" in nilai:
        return 100
    elif "< rp 1.000.000" in nilai:
        return 90
    elif "rp 1.000.000" in nilai and "rp 2.500.000" in nilai:
        return 70
    elif "rp 2.500.001" in nilai and "rp 4.000.000" in nilai:
        return 40
    elif "> rp 4.000.000" in nilai:
        return 20

    return 50


# =========================================================
# PENILAIAN C3: KONDISI TEMPAT TINGGAL
# =========================================================

SKOR_RUMAH = {
    "Bebas Sewa / Menumpang": 100,
    "Rumah Dinas": 80,
    "Kontrak / Sewa": 90,
    "Milik Sendiri": 40
}

SKOR_LISTRIK = {
    "Tidak Ada Listrik": 100,
    "Genset / Mandiri": 80,
    "Menumpang (Sambungan Dari Pihak Lain)": 60,
    "Pln": 20
}

SKOR_TANAH = {
    "Tidak Memiliki Tanah (0 M2)": 100,
    "Sangat Sempit / Padat (< 50 M2)": 90,
    "Sederhana / Standar Subsidi (50-100 M2)": 70,
    "Menengah Luas (101-200 M2)": 40,
    "Sangat Luas (> 200 M2)": 20
}

SKOR_BANGUNAN = {
    "Sangat Sempit / Hunian Darurat (< 21 M2)": 100,
    "Kecil / Standar Mbr (21 - 36 M2)": 80,
    "Sederhana Menengah (37-60 M2)": 60,
    "Menengah Luas (61-100 M2)": 40,
    "Besar (> 100 M2)": 20
}

SKOR_AIR = {
    "Sungai / Danau / Waduk": 100,
    "Air Hujan": 80,
    "Sumur Gali Terlindung": 60,
    "Mata Air": 50,
    "Sumur Bor / Pompa Listrik": 30,
    "Leding / Pdam": 20
}

SKOR_MCK = {
    "Berbagi Pakai": 100,
    "Kepemilikan Sendiri Diluar": 60,
    "Kepemilikan Sendiri Didalam": 20
}


def _cari_skor(nilai, aturan):
    teks = str(nilai).strip().casefold()
    for kategori, skor in aturan.items():
        if teks == kategori.casefold():
            return skor
    return np.nan


def hitung_c3(row):
    rumah = _cari_skor(row["Kepemilikan Rumah"], SKOR_RUMAH)
    listrik = _cari_skor(row["Sumber Listrik"], SKOR_LISTRIK)
    tanah = _cari_skor(row["Luas Tanah"], SKOR_TANAH)
    bangunan = _cari_skor(row["Luas Bangunan"], SKOR_BANGUNAN)
    air = _cari_skor(row["Sumber Air"], SKOR_AIR)
    mck = _cari_skor(row["MCK"], SKOR_MCK)

    skor = np.nanmean([rumah, listrik, tanah, bangunan, air, mck])

    return {
        "Skor_Rumah": rumah,
        "Skor_Listrik": listrik,
        "Skor_Tanah": tanah,
        "Skor_Bangunan": bangunan,
        "Skor_Air": air,
        "Skor_MCK": mck,
        "Skor_C3": skor,
        "Indeks_C3": skor / 100
    }




# =========================================================
# PENILAIAN C4: TANGGUNGAN, PRESTASI, DAN JARAK
# =========================================================

SKOR_TANGGUNGAN = {
    "1": 20, "2": 30, "3": 40,
    "4": 60, "5": 80, ">6": 100
}

SKOR_PRESTASI = {
    "Tidak Ada Prestasi": 20,
    "Tingkat Sekolah": 40,
    "Tingkat Kabupaten/Kota": 60,
    "Tingkat Provinsi": 80,
    "Tingkat Nasional": 100
}

SKOR_JARAK = {
    "P1": 30, "P2": 25, "P3": 20,
    "P4": 15, "P5": 10
}


def tentukan_prioritas_jarak(row, cfg):
    prioritas = str(row.get("Prioritas Jarak", "")).strip().upper()

    if prioritas in SKOR_JARAK:
        return prioritas

    jarak = pd.to_numeric(
        row.get("Jarak Pusat Kota (KM)", np.nan),
        errors="coerce"
    )

    if pd.isna(jarak):
        return None

    if jarak > 30:
        return "P1"
    elif jarak >= 21:
        return "P2"
    elif jarak >= 11:
        return "P3"
    elif jarak >= 5:
        return "P4"
    else:
        return "P5"


def hitung_c4(row, cfg=None):
    tanggungan = _cari_skor(
        row.get("Jumlah Tanggungan", ""),
        SKOR_TANGGUNGAN
    )

    prestasi = _cari_skor(
        row.get("Prestasi Siswa", ""),
        SKOR_PRESTASI
    )

 jarak_km = pd.to_numeric(
    row.get("Jarak Pusat Kota (KM)", np.nan),
    errors="coerce"
)
    
    jarak = nilai_jarak_pusat_kota(jarak_km)

prioritas = (
    "P1" if jarak_km > 30 else
    "P2" if jarak_km >= 21 else
    "P3" if jarak_km >= 11 else
    "P4" if jarak_km >= 5 else
    "P5"
) if pd.notna(jarak_km) else None

    faktor_jarak = (
        cfg.get("faktor_bobot_jarak", 1.0)
        if cfg else 1.0
    )

    nilai = np.array([tanggungan, prestasi, jarak], dtype=float)
    bobot = np.array([1.0, 1.0, faktor_jarak])

    valid = np.isfinite(nilai)

    if valid.any():
        skor = np.average(nilai[valid], weights=bobot[valid])
    else:
        skor = np.nan

    return {
        "Prioritas_Jarak": prioritas,
        "Skor_Tanggungan": tanggungan,
        "Skor_Prestasi": prestasi,
        "Skor_Jarak": jarak,
        "Skor_C4": skor,
        "Indeks_C4": skor / 100 if pd.notna(skor) else np.nan
    }


# =========================================================
# FUZZIFIKASI, INFERENSI 81 ATURAN, CENTROID
# =========================================================

def trimf(x, a, b, c):
    if x <= a or x >= c:
        return 0.0
    if x == b:
        return 1.0
    if x < b:
        return (x - a) / (b - a)
    return (c - x) / (c - b)


def trapmf(x, a, b, c, d):
    if b <= x <= c:
        return 1.0
    if a < x < b:
        return (x - a) / (b - a)
    if c < x < d:
        return (d - x) / (d - c)
    return 0.0


def fuzzifikasi(x):
    return {
        "rendah": trapmf(x, -0.2, 0.0, 0.25, 0.5),
        "sedang": trimf(x, 0.25, 0.5, 0.75),
        "tinggi": trapmf(x, 0.5, 0.75, 1.0, 1.2)
    }


KATEGORI = ["rendah", "sedang", "tinggi"]
KOMBINASI_ATURAN = list(itertools.product(KATEGORI, repeat=4))
SEMESTA_OUTPUT = np.linspace(0, 1, 101)

OUTPUT_MF = {
    "rendah": np.array([
        trapmf(x, -0.2, 0.0, 0.25, 0.5)
        for x in SEMESTA_OUTPUT
    ]),
    "sedang": np.array([
        trimf(x, 0.25, 0.5, 0.75)
        for x in SEMESTA_OUTPUT
    ]),
    "tinggi": np.array([
        trapmf(x, 0.5, 0.75, 1.0, 1.2)
        for x in SEMESTA_OUTPUT
    ])
}


def tentukan_output(aturan):
    nilai = [KATEGORI.index(x) for x in aturan]
    rata_rata = np.mean(nilai)

    if rata_rata < 0.67:
        return "rendah"
    elif rata_rata < 1.34:
        return "sedang"
    return "tinggi"


def hitung_centroid(row):
    nilai_input = [
        float(row["Indeks_C1"]),
        float(row["Indeks_C2"]),
        float(row["Indeks_C3"]),
        float(row["Indeks_C4"])
    ]

    keanggotaan = [fuzzifikasi(x) for x in nilai_input]
    agregasi = np.zeros(len(SEMESTA_OUTPUT))

    for aturan in KOMBINASI_ATURAN:
        kekuatan = min(
            keanggotaan[i][aturan[i]]
            for i in range(4)
        )

        output = tentukan_output(aturan)
        hasil_potong = np.minimum(
            kekuatan, OUTPUT_MF[output]
        )
        agregasi = np.maximum(agregasi, hasil_potong)

    penyebut = np.sum(agregasi)

    if penyebut == 0:
        return float(np.mean(nilai_input))

    return float(
        np.sum(SEMESTA_OUTPUT * agregasi) / penyebut
    )


def kategori_fuzzy(nilai, cfg=None):
    batas = (cfg or {}).get("fuzzy_membership", {})

    sangat = batas.get("sangat_layak_min", 0.75)
    layak = batas.get("layak_min", 0.55)
    pertimbangkan = batas.get("dipertimbangkan_min", 0.40)

    if nilai >= sangat:
        return "SANGAT LAYAK"
    elif nilai >= layak:
        return "LAYAK"
    elif nilai >= pertimbangkan:
        return "DIPERTIMBANGKAN"
    return "KURANG LAYAK"



# =========================================================
# PROSES PENILAIAN SELURUH DATA
# =========================================================

def evaluasi_dataframe(data, cfg):
    hasil = data.copy()

    hasil_c1 = hasil.apply(
        lambda row: pd.Series(hitung_c1(row, cfg)), axis=1
    )
    hasil_c2 = hasil.apply(
        lambda row: pd.Series(hitung_c2(row, cfg)), axis=1
    )
    hasil_c3 = hasil.apply(
        lambda row: pd.Series(hitung_c3(row)), axis=1
    )
    hasil_c4 = hasil.apply(
        lambda row: pd.Series(hitung_c4(row, cfg)), axis=1
    )

    for bagian in [hasil_c1, hasil_c2, hasil_c3, hasil_c4]:
        for kolom in bagian.columns:
            hasil[kolom] = bagian[kolom]

    hasil["Status_Administrasi"] = hasil["Flag_Gugur"].map({
        True: "GUGUR ADMINISTRATIF",
        False: "LOLOS ADMINISTRASI"
    })

    hasil["Indeks_Fuzzy"] = hasil.apply(
        hitung_centroid, axis=1
    )

    hasil["Kategori_Fuzzy"] = hasil["Indeks_Fuzzy"].apply(
        lambda nilai: kategori_fuzzy(nilai, cfg)
    )

    hasil["Skor_Pakar"] = (
        hasil[
            ["Indeks_C1", "Indeks_C2", "Indeks_C3", "Indeks_C4"]
        ].mean(axis=1) * 100
    ).round(2)

    hasil["Peringkat"] = np.nan

    lolos = hasil["Flag_Gugur"] == False

    urutan = hasil.loc[lolos].sort_values(
        ["Indeks_Fuzzy", "Skor_Pakar"],
        ascending=[False, False]
    )

    hasil.loc[urutan.index, "Peringkat"] = range(
        1, len(urutan) + 1
    )

    return hasil


# =========================================================
# ANALISIS SENSITIVITAS 3 SKENARIO
# =========================================================

def analisis_sensitivitas(data, cfg):
    import copy

    # SKENARIO 1: BASELINE
    cfg_baseline = copy.deepcopy(cfg)
    baseline = evaluasi_dataframe(
        data.copy(), cfg_baseline
    )

    # SKENARIO 2: AFIRMASI EKONOMI
    cfg_ekonomi = copy.deepcopy(cfg)
    cfg_ekonomi["faktor_bobot_ekonomi"] = 1.5
    cfg_ekonomi["faktor_bobot_kartu"] = 0.7

    ekonomi = evaluasi_dataframe(
        data.copy(), cfg_ekonomi
    )

    # SKENARIO 3: AFIRMASI WILAYAH TERPENCIL
    cfg_jarak = copy.deepcopy(cfg)
    cfg_jarak["faktor_bobot_jarak"] = 2.0

    jarak = evaluasi_dataframe(
        data.copy(), cfg_jarak
    )

    return baseline, ekonomi, jarak


# =========================================================
# PERBANDINGAN PERINGKAT DAN SPEARMAN
# =========================================================

def ringkasan_sensitivitas(baseline, ekonomi, jarak):
    kolom_id = "No_Pendaftaran"

    dasar = baseline[[kolom_id, "Peringkat"]].rename(
        columns={"Peringkat": "Rank_Baseline"}
    )

    hasil = dasar.merge(
        ekonomi[[kolom_id, "Peringkat"]].rename(
            columns={"Peringkat": "Rank_Ekonomi"}
        ),
        on=kolom_id
    )

    hasil = hasil.merge(
        jarak[[kolom_id, "Peringkat"]].rename(
            columns={"Peringkat": "Rank_Jarak"}
        ),
        on=kolom_id
    )

    hasil = hasil.dropna().copy()

    
    from math import sqrt

    def hitung_spearman(kolom_a, kolom_b):
        rank_a = hasil[kolom_a].rank().to_numpy()
        rank_b = hasil[kolom_b].rank().to_numpy()

        selisih = rank_a - rank_b
        n = len(hasil)

        if n < 2:
            return float("nan")

        jumlah_kuadrat = sum(d ** 2 for d in selisih)

        return 1 - (6 * jumlah_kuadrat) / (n * (n ** 2 - 1))

    rho_ekonomi = hitung_spearman(
        "Rank_Baseline", "Rank_Ekonomi"
    )

    rho_jarak = hitung_spearman(
        "Rank_Baseline", "Rank_Jarak"
    )


    hasil["Perubahan_Ekonomi"] = (
        hasil["Rank_Ekonomi"] - hasil["Rank_Baseline"]
    )

    hasil["Perubahan_Jarak"] = (
        hasil["Rank_Jarak"] - hasil["Rank_Baseline"]
    )

    ringkasan = pd.DataFrame({
        "Perbandingan": [
            "Baseline vs Afirmasi Ekonomi",
            "Baseline vs Afirmasi Wilayah Terpencil"
        ],
        "Spearman_Rho": [
            rho_ekonomi,
            rho_jarak
        ]
    })

    return hasil, ringkasan
    
# =========================================================
# METODE SAW KLASIK
# =========================================================

def evaluasi_saw(data):
    hasil = data.copy()

    kolom_kriteria = [
        "Indeks_C1",
        "Indeks_C2",
        "Indeks_C3",
        "Indeks_C4"
    ]

    # Bobot sama untuk empat kriteria
    bobot = np.array([0.25, 0.25, 0.25, 0.25])

    # Perhitungan SAW
    hasil["Skor_SAW"] = (
        hasil[kolom_kriteria].fillna(0).to_numpy() @ bobot
    )

    hasil["Peringkat_SAW"] = np.nan

    lolos = hasil["Flag_Gugur"] == False

    urutan = hasil.loc[lolos].sort_values(
        "Skor_SAW",
        ascending=False
    )

    hasil.loc[urutan.index, "Peringkat_SAW"] = range(
        1, len(urutan) + 1
    )

    return hasil

# =====================================================
# KRITERIA KE-15: JARAK PUSAT KOTA
# =====================================================

def nilai_jarak_pusat_kota(jarak):
    if pd.isna(jarak):
        return np.nan

    jarak = float(jarak)

    if jarak > 30:
        return 30
    elif jarak >= 21:
        return 25
    elif jarak >= 11:
        return 20
    elif jarak >= 5:
        return 15
    else:
        return 10

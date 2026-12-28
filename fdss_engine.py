
import itertools
import re
import numpy as np
import pandas as pd


# =========================================================
# 1. FUNGSI MEMBERSHIP FUZZY
# =========================================================

def triangular_mf(x, a, b, c):
    x = np.asarray(x, dtype=float)
    kiri = np.divide(x - a, b - a, out=np.zeros_like(x), where=(b != a))
    kanan = np.divide(c - x, c - b, out=np.zeros_like(x), where=(c != b))
    hasil = np.maximum(0, np.minimum(kiri, kanan))
    hasil = np.where(x == b, 1.0, hasil)
    return np.clip(hasil, 0, 1)


def trapezoidal_mf(x, a, b, c, d):
    x = np.asarray(x, dtype=float)
    hasil = np.zeros_like(x)

    if b > a:
        naik = (x - a) / (b - a)
    else:
        naik = np.ones_like(x)

    if d > c:
        turun = (d - x) / (d - c)
    else:
        turun = np.ones_like(x)

    hasil = np.maximum(
        0,
        np.minimum(
            np.minimum(naik, 1),
            np.minimum(turun, 1)
        )
    )

    hasil = np.where((x >= b) & (x <= c), 1.0, hasil)
    return np.clip(hasil, 0, 1)


def trimf(x, params):
    return triangular_mf(x, *params)


def trapmf(x, params):
    return trapezoidal_mf(x, *params)


# =========================================================
# 2. FUNGSI PEMBERSIHAN NILAI
# =========================================================

def _teks(nilai):
    if pd.isna(nilai):
        return ""

    return str(nilai).strip().casefold()


def _angka(nilai):
    if pd.isna(nilai):
        return np.nan

    if isinstance(nilai, (int, float, np.number)):
        return float(nilai)

    teks = str(nilai).strip()
    angka = re.findall(r"-?\d+(?:[.,]\d+)?", teks)

    if not angka:
        return np.nan

    return float(angka[0].replace(",", "."))


def _rata_aman(nilai):
    angka = pd.to_numeric(
        pd.Series(nilai),
        errors="coerce"
    ).dropna()

    if angka.empty:
        return 50.0

    return float(angka.mean())


def _nilai_konfigurasi(cfg, bagian, nama, default):
    return cfg.get(bagian, {}).get(nama, default)


# =========================================================
# 3. KRITERIA C1 - ADMINISTRASI DAN DTSEN
# =========================================================

def hitung_c1(row, cfg):
    aturan = cfg.get("bobot_khusus", {})

    skor_aktif = float(aturan.get("aktif_dtsen", 100))
    skor_kip = float(aturan.get("no_kip", 100))
    skor_kks = float(aturan.get("no_kks", 100))

    desil_config = aturan.get(
        "desil",
        {"1": 150, "2": 100, "3": 70, "4": 30}
    )

    aktif = _teks(row.get("Aktif DTSEN", ""))
    no_kip = _teks(row.get("No. KIP", row.get("No_KIP", "")))
    no_kks = _teks(row.get("No. KKS", row.get("No_KKS", "")))

    desil = _angka(row.get("Desil DTSEN", row.get("Desil_DTSEN", np.nan)))

    skor_dtsen = skor_aktif if aktif in [
        "aktif", "ya", "true", "1"
    ] else 0

    skor_kip = skor_kip if no_kip in [
        "", "-", "tidak diketahui", "nan", "none"
    ] else 0

    skor_kks = skor_kks if no_kks in [
        "", "-", "tidak diketahui", "nan", "none"
    ] else 0

    skor_desil = 0

    if not np.isnan(desil):
        skor_desil = float(
            desil_config.get(str(int(desil)), 0)
        )

    faktor_kartu = float(
        cfg.get("faktor_bobot_kartu", 1.0)
    )

    skor = (
        skor_dtsen
        + (skor_kip * faktor_kartu)
        + (skor_kks * faktor_kartu)
        + skor_desil
    )

    # Nilai maksimum dihitung dinamis dari konfigurasi dasar.
    skor_maksimum = (
        skor_aktif
        + skor_kip
        + skor_kks
        + max(
            [float(v) for v in desil_config.values()],
            default=0
        )
    )

    indeks = skor / skor_maksimum if skor_maksimum > 0 else 0

    flag_gugur = (
        not np.isnan(desil)
        and 5 <= desil <= 10
    )

    return {
        "Skor_C1": skor,
        "Indeks_C1": float(np.clip(indeks, 0, 1)),
        "Flag_Gugur": bool(flag_gugur)
    }


# =========================================================
# 4. KRITERIA C2 - KONDISI EKONOMI
# =========================================================

def nilai_pekerjaan(nilai):
    teks = _teks(nilai)

    aturan = {
        "tidak bekerja": 100,
        "tidak bekerja/ibu rumah tangga": 100,
        "buruh": 90,
        "petani": 85,
        "nelayan": 85,
        "pedagang kecil": 80,
        "wiraswasta": 65,
        "karyawan swasta": 55,
        "pegawai swasta": 55,
        "pns": 30,
        "asn": 30,
        "tni": 25,
        "polri": 25
    }

    for kunci, skor in aturan.items():
        if kunci in teks:
            return skor

    return 50


def nilai_penghasilan(nilai):
    teks = _teks(nilai)

    if not teks or teks in ["nan", "tidak diketahui"]:
        return 50

    if any(x in teks for x in [
        "tidak berpenghasilan",
        "tidak ada penghasilan",
        "tidak bekerja"
    ]):
        return 100

    angka = _angka(teks)

    if angka is not None and not np.isnan(angka):
        if angka < 1_000_000:
            return 100
        elif angka <= 2_500_000:
            return 80
        elif angka <= 4_000_000:
            return 60
        return 30

    return 50


def hitung_c2(row, cfg):
    ayah = nilai_pekerjaan(
        row.get("Pekerjaan Ayah", "")
    )

    ibu = nilai_pekerjaan(
        row.get("Pekerjaan Ibu", "")
    )

    penghasilan_ayah = nilai_penghasilan(
        row.get("Penghasilan Ayah", "")
    )

    penghasilan_ibu = nilai_penghasilan(
        row.get("Penghasilan Ibu", "")
    )

    skor = np.mean([
        ayah,
        ibu,
        penghasilan_ayah,
        penghasilan_ibu
    ])

    faktor = float(
        cfg.get("faktor_bobot_ekonomi", 1.0)
    )

    skor = min(100, skor * faktor)

    return {
        "Skor_C2": float(skor),
        "Indeks_C2": float(np.clip(skor / 100, 0, 1))
    }


# =========================================================
# 5. KRITERIA C3 - KONDISI TEMPAT TINGGAL
# =========================================================

def _cari_skor(nilai, aturan, default=50):
    teks = _teks(nilai)

    if not teks:
        return default

    for kunci, skor in aturan.items():
        if _teks(kunci) == teks:
            return skor

    for kunci, skor in aturan.items():
        if _teks(kunci) in teks:
            return skor

    return default


def hitung_c3(row, cfg):
    aturan = {
        "Kepemilikan Rumah": {
            "menumpang": 100,
            "kontrak": 85,
            "sewa": 85,
            "milik orang tua": 70,
            "milik sendiri": 30
        },
        "Sumber Listrik": {
            "tidak ada": 100,
            "menumpang": 90,
            "450 watt": 80,
            "900 watt": 60,
            "1300 watt": 35,
            "2200 watt": 20
        },
        "Luas Tanah": {
            "< 50": 100,
            "50-100": 80,
            "101-200": 55,
            "> 200": 25
        },
        "Luas Bangunan": {
            "< 36": 100,
            "36-45": 80,
            "46-70": 55,
            "> 70": 25
        },
        "Sumber Air": {
            "sungai": 100,
            "sumur": 80,
            "air hujan": 90,
            "pd am": 40,
            "pdam": 40
        },
        "MCK": {
            "tidak ada": 100,
            "umum": 90,
            "bersama": 75,
            "sendiri": 35
        }
    }

    daftar_skor = []

    for kolom, mapping in aturan.items():
        daftar_skor.append(
            _cari_skor(
                row.get(kolom, ""),
                mapping
            )
        )

    skor = _rata_aman(daftar_skor)

    return {
        "Skor_C3": float(skor),
        "Indeks_C3": float(np.clip(skor / 100, 0, 1))
    }


# =========================================================
# 6. KRITERIA C4 - TANGGUNGAN, PRESTASI, DAN JARAK
# =========================================================

def nilai_tanggungan(nilai):
    angka = _angka(nilai)

    if np.isnan(angka):
        return 50

    if angka >= 5:
        return 100
    elif angka >= 3:
        return 80
    elif angka >= 2:
        return 60
    return 30


def nilai_prestasi(nilai):
    teks = _teks(nilai)

    if not teks or teks in [
        "tidak ada",
        "tidak memiliki",
        "nan"
    ]:
        return 30

    if "internasional" in teks:
        return 100
    if "nasional" in teks:
        return 90
    if "provinsi" in teks:
        return 80
    if "kabupaten" in teks or "kota" in teks:
        return 70
    if "sekolah" in teks:
        return 50

    return 40


def nilai_jarak_pusat_kota(jarak, cfg=None):
    if cfg is None:
        cfg = {}

    aturan = cfg.get(
        "kriteria_15_jarak_km",
        {}
    ).get("aturan", [])

    km = _angka(jarak)

    if np.isnan(km):
        return 10

    for item in aturan:
        kondisi = item.get("kondisi", "")

        if kondisi == ">30" and km > 30:
            return float(item.get("poin", 30))

        if kondisi == "21-30" and 21 <= km <= 30:
            return float(item.get("poin", 25))

        if kondisi == "11-20" and 11 <= km <= 20:
            return float(item.get("poin", 20))

        if kondisi == "5-10" and 5 <= km <= 10:
            return float(item.get("poin", 15))

        if kondisi == "<5" and km < 5:
            return float(item.get("poin", 10))

    # Aturan default jika konfigurasi belum tersedia.
    if km > 30:
        return 30
    if km >= 21:
        return 25
    if km >= 11:
        return 20
    if km >= 5:
        return 15
    return 10


def tentukan_prioritas_jarak(jarak, cfg=None):
    if cfg is None:
        cfg = {}

    aturan = cfg.get(
        "kriteria_15_jarak_km",
        {}
    ).get("aturan", [])

    km = _angka(jarak)

    if np.isnan(km):
        return "P5"

    for item in aturan:
        kondisi = item.get("kondisi", "")

        if kondisi == ">30" and km > 30:
            return item.get("prioritas", "P1")

        if kondisi == "21-30" and 21 <= km <= 30:
            return item.get("prioritas", "P2")

        if kondisi == "11-20" and 11 <= km <= 20:
            return item.get("prioritas", "P3")

        if kondisi == "5-10" and 5 <= km <= 10:
            return item.get("prioritas", "P4")

        if kondisi == "<5" and km < 5:
            return item.get("prioritas", "P5")

    if km > 30:
        return "P1"
    if km >= 21:
        return "P2"
    if km >= 11:
        return "P3"
    if km >= 5:
        return "P4"
    return "P5"


def hitung_c4(row, cfg):
    tanggungan = nilai_tanggungan(
        row.get("Jumlah Tanggungan", 0)
    )

    prestasi = nilai_prestasi(
        row.get("Prestasi Siswa", "")
    )

    jarak = nilai_jarak_pusat_kota(
        row.get("Jarak Pusat Kota (KM)", np.nan),
        cfg
    )

    bobot = cfg.get(
        "bobot_prioritas_umum",
        {
            "P1": 30,
            "P2": 25,
            "P3": 20,
            "P4": 15,
            "P5": 10,
            "P6": 5
        }
    )

    prioritas = tentukan_prioritas_jarak(
        row.get("Jarak Pusat Kota (KM)", np.nan),
        cfg
    )

    faktor_jarak = float(
        cfg.get("faktor_bobot_jarak", 1.0)
    )

    skor_jarak = jarak * faktor_jarak

    skor = np.mean([
        tanggungan,
        prestasi,
        min(100, skor_jarak * 100 / 30)
    ])

    return {
        "Skor_C4": float(skor),
        "Indeks_C4": float(np.clip(skor / 100, 0, 1)),
        "Prioritas_Jarak": prioritas
    }


# =========================================================
# 7. FUZZY INFERENCE SYSTEM
#    Mamdani: fuzzifikasi, aturan, agregasi, centroid
# =========================================================

KATEGORI = ["rendah", "sedang", "tinggi"]

KOMBINASI_ATURAN = list(
    itertools.product(KATEGORI, repeat=4)
)

UNIVERSE_OUTPUT = np.linspace(0, 1, 1001)


def fuzzifikasi(nilai):
    nilai = float(np.clip(nilai, 0, 1))

    return {
        "rendah": float(
            trapmf(nilai, [0, 0, 0.25, 0.5])
        ),
        "sedang": float(
            trimf(nilai, [0.25, 0.5, 0.75])
        ),
        "tinggi": float(
            trapmf(nilai, [0.5, 0.75, 1, 1])
        )
    }


def _membership_output():
    return {
        "rendah": trapmf(
            UNIVERSE_OUTPUT,
            [0, 0, 0.25, 0.5]
        ),
        "sedang": trimf(
            UNIVERSE_OUTPUT,
            [0.25, 0.5, 0.75]
        ),
        "tinggi": trapmf(
            UNIVERSE_OUTPUT,
            [0.5, 0.75, 1, 1]
        )
    }


OUTPUT_MF = _membership_output()


def tentukan_output(kombinasi):
    tingkat = {
        "rendah": 0,
        "sedang": 1,
        "tinggi": 2
    }

    rata = np.mean([
        tingkat[x] for x in kombinasi
    ])

    if rata < 0.75:
        return "rendah"

    if rata < 1.5:
        return "sedang"

    return "tinggi"


def hitung_centroid(indeks):
    nilai = [
        float(np.clip(x, 0, 1))
        for x in indeks
    ]

    fuzz = [
        fuzzifikasi(x)
        for x in nilai
    ]

    agregasi = np.zeros_like(UNIVERSE_OUTPUT)

    for kombinasi in KOMBINASI_ATURAN:
        kekuatan = min([
            fuzz[i][kombinasi[i]]
            for i in range(4)
        ])

        if kekuatan <= 0:
            continue

        output = tentukan_output(kombinasi)

        hasil_aturan = np.minimum(
            kekuatan,
            OUTPUT_MF[output]
        )

        agregasi = np.maximum(
            agregasi,
            hasil_aturan
        )

    penyebut = np.sum(agregasi)

    if penyebut == 0:
        return float(np.mean(nilai))

    centroid = np.sum(
        UNIVERSE_OUTPUT * agregasi
    ) / penyebut

    return float(np.clip(centroid, 0, 1))


def kategori_fuzzy(nilai, cfg=None):
    if cfg is None:
        cfg = {}

    aturan = cfg.get(
        "fuzzy_membership",
        {}
    )

    sangat_layak = float(
        aturan.get("sangat_layak_min", 0.75)
    )

    layak = float(
        aturan.get("layak_min", 0.55)
    )

    dipertimbangkan = float(
        aturan.get("dipertimbangkan_min", 0.4)
    )

    if nilai >= sangat_layak:
        return "SANGAT LAYAK"

    if nilai >= layak:
        return "LAYAK"

    if nilai >= dipertimbangkan:
        return "DIPERTIMBANGKAN"

    return "KURANG LAYAK"


# =========================================================
# 8. EVALUASI SELURUH DATA KANDIDAT
# =========================================================

def evaluasi_dataframe(data, cfg):
    hasil = data.copy()

    hasil.columns = hasil.columns.str.strip()

    daftar_c1 = hasil.apply(
        lambda row: hitung_c1(row, cfg),
        axis=1
    )

    daftar_c2 = hasil.apply(
        lambda row: hitung_c2(row, cfg),
        axis=1
    )

    daftar_c3 = hasil.apply(
        lambda row: hitung_c3(row, cfg),
        axis=1
    )

    daftar_c4 = hasil.apply(
        lambda row: hitung_c4(row, cfg),
        axis=1
    )

    for kolom in ["Skor_C1", "Indeks_C1", "Flag_Gugur"]:
        hasil[kolom] = [
            x[kolom] for x in daftar_c1
        ]

    for kolom in ["Skor_C2", "Indeks_C2"]:
        hasil[kolom] = [
            x[kolom] for x in daftar_c2
        ]

    for kolom in ["Skor_C3", "Indeks_C3"]:
        hasil[kolom] = [
            x[kolom] for x in daftar_c3
        ]

    for kolom in [
        "Skor_C4",
        "Indeks_C4",
        "Prioritas_Jarak"
    ]:
        hasil[kolom] = [
            x[kolom] for x in daftar_c4
        ]

    kolom_indeks = [
        "Indeks_C1",
        "Indeks_C2",
        "Indeks_C3",
        "Indeks_C4"
    ]

    hasil["Indeks_Fuzzy"] = hasil.apply(
        lambda row: hitung_centroid([
            row[k] for k in kolom_indeks
        ]),
        axis=1
    )

    hasil["Kategori_Fuzzy"] = hasil[
        "Indeks_Fuzzy"
    ].apply(
        lambda x: kategori_fuzzy(x, cfg)
    )

    hasil["Skor_Pakar"] = (
        hasil[kolom_indeks].mean(axis=1) * 100
    )

    hasil["Status_Administrasi"] = np.where(
        hasil["Flag_Gugur"],
        "GUGUR ADMINISTRATIF",
        "LOLOS ADMINISTRASI"
    )

    hasil["Peringkat"] = np.nan

    valid = ~hasil["Flag_Gugur"].astype(bool)

    # Pemeringkatan menggunakan Indeks_Fuzzy dan Skor_Pakar.
    # Kandidat dengan kedua nilai sama memperoleh peringkat sama.
    skor_gabungan = (
        hasil.loc[valid, "Indeks_Fuzzy"]
        + hasil.loc[valid, "Skor_Pakar"] * 1e-10
    )

    hasil.loc[valid, "Peringkat"] = (
        skor_gabungan.rank(
            ascending=False,
            method="min"
        )
    )

    hasil["Peringkat"] = hasil[
        "Peringkat"
    ].astype("Int64")

    hasil = hasil.sort_values(
        ["Flag_Gugur", "Peringkat"],
        ascending=[True, True],
        na_position="last"
    ).reset_index(drop=True)

    return hasil


# =========================================================
# 9. ANALISIS SENSITIVITAS
# =========================================================

def analisis_sensitivitas(data, cfg):
    baseline = evaluasi_dataframe(
        data.copy(),
        cfg.copy()
    )

    cfg_ekonomi = cfg.copy()
    cfg_ekonomi["faktor_bobot_ekonomi"] = 1.5
    cfg_ekonomi["faktor_bobot_kartu"] = 0.7

    ekonomi = evaluasi_dataframe(
        data.copy(),
        cfg_ekonomi
    )

    cfg_jarak = cfg.copy()
    cfg_jarak["faktor_bobot_jarak"] = 2.0

    jarak = evaluasi_dataframe(
        data.copy(),
        cfg_jarak
    )

    return baseline, ekonomi, jarak


def ringkasan_sensitivitas(baseline, ekonomi, jarak):
    kolom_id = "No_Pendaftaran"

    def ambil_peringkat(data, nama):
        return data[
            [kolom_id, "Peringkat"]
        ].rename(
            columns={"Peringkat": nama}
        )

    ringkasan = ambil_peringkat(
        baseline, "Rank_Baseline"
    ).merge(
        ambil_peringkat(
            ekonomi, "Rank_Ekonomi"
        ),
        on=kolom_id,
        how="left"
    ).merge(
        ambil_peringkat(
            jarak, "Rank_Jarak"
        ),
        on=kolom_id,
        how="left"
    )

    ringkasan["Perubahan_Ekonomi"] = (
        ringkasan["Rank_Ekonomi"]
        - ringkasan["Rank_Baseline"]
    )

    ringkasan["Perubahan_Jarak"] = (
        ringkasan["Rank_Jarak"]
        - ringkasan["Rank_Baseline"]
    )

    ringkasan["Status_Perubahan"] = np.where(
        (
            ringkasan["Perubahan_Ekonomi"].fillna(0) == 0
        ) & (
            ringkasan["Perubahan_Jarak"].fillna(0) == 0
        ),
        "TETAP",
        "BERUBAH"
    )

    korelasi = pd.DataFrame([
        {
            "Perbandingan": "Baseline vs Ekonomi",
            "Spearman": baseline[
                "Peringkat"
            ].corr(
                ekonomi["Peringkat"],
                method="spearman"
            )
        },
        {
            "Perbandingan": "Baseline vs Jarak",
            "Spearman": baseline[
                "Peringkat"
            ].corr(
                jarak["Peringkat"],
                method="spearman"
            )
        }
    ])

    return ringkasan, korelasi


# =========================================================
# 10. PEMBANDING METODE SAW
# =========================================================

def evaluasi_saw(data):
    hasil = data.copy()

    kolom = [
        "Indeks_C1",
        "Indeks_C2",
        "Indeks_C3",
        "Indeks_C4"
    ]

    bobot = [0.25, 0.25, 0.25, 0.25]

    hasil["Skor_SAW"] = sum(
        hasil[k] * b
        for k, b in zip(kolom, bobot)
    )

    if "Flag_Gugur" not in hasil.columns:
        hasil["Flag_Gugur"] = False

    valid = ~hasil["Flag_Gugur"].fillna(False).astype(bool)

    hasil["Peringkat_SAW"] = pd.Series(
        pd.NA,
        index=hasil.index,
        dtype="Int64"
    )

    hasil.loc[valid, "Peringkat_SAW"] = (
        hasil.loc[valid, "Skor_SAW"].rank(
            ascending=False,
            method="min"
        ).astype("Int64")
    )

    hasil["Peringkat"] = hasil["Peringkat_SAW"]

    return hasil.sort_values(
        "Peringkat_SAW",
        ascending=True,
        na_position="last"
    ).reset_index(drop=True)

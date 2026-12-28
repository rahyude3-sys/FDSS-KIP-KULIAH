    conn.execute("""
        INSERT INTO audit_trail (waktu, aktivitas, pengguna, keterangan)
        VALUES (?, ?, ?, ?)
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        str(aktivitas), str(pengguna), str(keterangan)
    ))
    conn.commit()
    conn.close()


def simpan_riwayat_evaluasi(hasil, jenis):
    waktu = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    jumlah = len(hasil)
    gugur = int(hasil["Flag_Gugur"].fillna(False).astype(bool).sum()) if "Flag_Gugur" in hasil else 0
    conn = koneksi_db()
    conn.execute("""
        INSERT INTO hasil_evaluasi_fdss
        (waktu_evaluasi, jenis_evaluasi, jumlah_data, jumlah_lolos, jumlah_gugur, file_hasil)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (waktu, jenis, jumlah, jumlah - gugur, gugur, os.path.basename(file_data)))
    conn.commit()
    conn.close()


def backup_database():
    os.makedirs(folder_aman, exist_ok=True)
    waktu = datetime.now().strftime("%Y%m%d_%H%M%S")
    tujuan_path = os.path.join(folder_aman, f"database_fdss_backup_{waktu}.db")
    sumber = koneksi_db()
    tujuan = sqlite3.connect(tujuan_path)
    try:
        sumber.backup(tujuan)
    finally:
        tujuan.close()
        sumber.close()
    return tujuan_path


def backup_config():
    os.makedirs(folder_aman, exist_ok=True)
    waktu = datetime.now().strftime("%Y%m%d_%H%M%S")
    tujuan = os.path.join(folder_aman, f"rules_config_backup_{waktu}.json")
    with open(config_path, "r", encoding="utf-8") as sumber:
        data_lama = json.load(sumber)
    with open(tujuan, "w", encoding="utf-8") as file:
        json.dump(data_lama, file, indent=4, ensure_ascii=False)
    return tujuan


def normalisasi_flag(data):

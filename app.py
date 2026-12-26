

import streamlit as st
import pandas as pd
import os
import json

st.set_page_config(
    page_title="FDSS KIP Kuliah",
    page_icon="🎓",
    layout="wide"
)

st.title("Sistem Pendukung Keputusan KIP Kuliah")
st.caption("Universitas Lembah Dempo | Metode FDSS")

folder = os.path.dirname(__file__)
file_data = os.path.join(folder, "hasil_demo_streamlit.csv")

df = pd.read_csv(file_data)

portal = st.sidebar.radio(
    "Pilih Portal",
    ["Publik", "Pendaftar", "Operator", "Admin"]
)

if portal == "Publik":
    st.header("Portal Publik")
    st.write("Informasi hasil seleksi KIP Kuliah.")
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Kandidat", len(df))
    c2.metric("Lolos Administrasi", int((~df["Flag_Gugur"]).sum()))
    c3.metric("Gugur Administratif", int(df["Flag_Gugur"].sum()))
    st.subheader("Daftar Hasil Pemeringkatan")
    st.dataframe(df, use_container_width=True)

elif portal == "Pendaftar":
    st.header("Portal Pendaftar")
    nomor = st.text_input("Masukkan Nomor Pendaftaran")
    if nomor:
        hasil = df[df["No_Pendaftaran"].astype(str) == nomor.strip()]
        if not hasil.empty:
            st.dataframe(hasil, use_container_width=True)
        else:
            st.warning("Nomor pendaftaran tidak ditemukan.")

elif portal == "Operator":
    st.header("Portal Operator")
    st.write("Pemantauan dan penyaringan hasil penilaian.")
    status = st.selectbox(
        "Filter Status Administrasi",
        ["Semua", "LOLOS ADMINISTRASI", "GUGUR ADMINISTRATIF"]
    )
    if status == "Semua":
        tampil = df
    else:
        tampil = df[df["Status_Administrasi"] == status]
    st.dataframe(tampil, use_container_width=True)
    st.metric("Jumlah Data Ditampilkan", len(tampil))

elif portal == "Admin":
    st.header("Portal Administrator")
    st.write("Ringkasan pengelolaan sistem.")
    st.metric("Total Data Kandidat", len(df))
    st.subheader("Konfigurasi Aturan")
    file_config = os.path.join(folder, "rules_config.json")
    if os.path.exists(file_config):
        with open(file_config, encoding="utf-8") as f:
            config = json.load(f)
        st.json(config)
    st.subheader("Data Hasil Penilaian")
    st.dataframe(df, use_container_width=True)

st.caption("Dataset merupakan data simulasi untuk keperluan UAS.")

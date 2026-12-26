
import streamlit as st
import pandas as pd
import os

st.set_page_config(page_title="Sistem FDSS KIP Kuliah", page_icon="🎓", layout="wide")

st.title("Sistem Pendukung Keputusan KIP Kuliah")
st.subheader("Universitas Lembah Dempo")
st.write("Metode Fuzzy Decision Support System (FDSS)")

file_data = os.path.join(os.path.dirname(__file__), "hasil_demo_streamlit.csv")

if os.path.exists(file_data):
    df = pd.read_csv(file_data)

    st.metric("Total Kandidat", len(df))
    if "Flag_Gugur" in df.columns:
        st.metric("Lolos Administrasi", int((df["Flag_Gugur"] == False).sum()))
        st.metric("Gugur Administratif", int((df["Flag_Gugur"] == True).sum()))

    st.subheader("Hasil Pemeringkatan")
    st.dataframe(df, use_container_width=True)
else:
    st.error("File data demo belum tersedia.")

import streamlit as st
import pandas as pd
import sqlite3
import altair as alt
from datetime import datetime
import numpy as np

st.set_page_config(page_title="Financeiro Empresarial", layout="wide")

# =========================
# BANCO DE DADOS
# =========================
def init_db():
    conn = sqlite3.connect("financeiro.db")
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS titulos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        descricao TEXT,
        categoria TEXT,
        tipo TEXT,
        valor_total REAL,
        valor_pago REAL,
        data_emissao TEXT,
        data_vencimento TEXT,
        data_pagamento TEXT,
        status TEXT,
        parcela INTEGER,
        total_parcelas INTEGER,
        cliente_fornecedor TEXT
    )
    """)
    conn.commit()
    conn.close()

def executar(query, params=()):
    conn = sqlite3.connect("financeiro.db")
    c = conn.cursor()
    c.execute(query, params)
    conn.commit()
    conn.close()

def carregar():
    conn = sqlite3.connect("financeiro.db")
    df = pd.read_sql("SELECT * FROM titulos", conn)
    conn.close()
    return df

init_db()

st.title("💼 Sistema Financeiro Empresarial")

tabs = st.tabs([
    "📊 Dashboard",
    "➕ Novo Lançamento",
    "📋 Gestão de Títulos",
    "📅 Fluxo Futuro"
])

df = carregar()

# =========================
# DASHBOARD
# =========================
with tabs[0]:

    if df.empty:
        st.info("Sem registros.")
    else:
        df["valor_total"] = pd.to_numeric(df["valor_total"])
        df["valor_pago"] = pd.to_numeric(df["valor_pago"])

        df["saldo_aberto"] = df["valor_total"] - df["valor_pago"]

        aberto = df[df["status"]=="Aberto"]["saldo_aberto"].sum()
        pago = df["valor_pago"].sum()
        atrasado = df[df["status"]=="Atrasado"]["saldo_aberto"].sum()

        col1,col2,col3 = st.columns(3)
        col1.metric("💰 Em Aberto", f"R$ {aberto:,.2f}")
        col2.metric("✅ Total Pago", f"R$ {pago:,.2f}")
        col3.metric("🚨 Atrasado", f"R$ {atrasado:,.2f}")

# =========================
# NOVO LANÇAMENTO
# =========================
with tabs[1]:

    with st.form("novo"):

        col1,col2 = st.columns(2)
        descricao = col1.text_input("Descrição")
        cliente = col2.text_input("Cliente / Fornecedor")

        categoria = st.selectbox("Categoria",
            ["Serviços","Aluguel","Fornecedores","Impostos",
             "Salário","Vendas","Outros"])

        tipo = st.radio("Tipo",["Pagar","Receber"],horizontal=True)
        valor = st.number_input("Valor Total",min_value=0.0,format="%.2f")

        col3,col4 = st.columns(2)
        emissao = col3.date_input("Data Emissão",datetime.today())
        vencimento = col4.date_input("Data Vencimento",datetime.today())

        parcelas = st.number_input("Parcelas",1,36,1)

        submit = st.form_submit_button("Salvar")

        if submit and descricao and valor>0:

            for p in range(1,parcelas+1):
                venc = pd.to_datetime(vencimento) + pd.DateOffset(months=p-1)

                status = "Aberto"
                if venc < pd.Timestamp.today():
                    status = "Atrasado"

                executar("""
                INSERT INTO titulos
                (descricao,categoria,tipo,valor_total,valor_pago,
                 data_emissao,data_vencimento,data_pagamento,
                 status,parcela,total_parcelas,cliente_fornecedor)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                """,(
                    descricao,
                    categoria,
                    tipo,
                    valor/parcelas,
                    0,
                    str(emissao),
                    str(venc.date()),
                    None,
                    status,
                    p,
                    parcelas,
                    cliente
                ))

            st.success("Título(s) lançado(s)!")
            st.rerun()

# =========================
# GESTÃO DE TÍTULOS
# =========================
with tabs[2]:

    if df.empty:
        st.info("Sem registros.")
    else:

        df["saldo_aberto"] = df["valor_total"] - df["valor_pago"]

        for index,row in df.iterrows():

            with st.expander(f"{row['descricao']} | Parcela {row['parcela']}/{row['total_parcelas']}"):

                st.write(f"Cliente/Fornecedor: {row['cliente_fornecedor']}")
                st.write(f"Vencimento: {row['data_vencimento']}")
                st.write(f"Valor Total: R$ {row['valor_total']:,.2f}")
                st.write(f"Pago: R$ {row['valor_pago']:,.2f}")
                st.write(f"Saldo: R$ {row['saldo_aberto']:,.2f}")
                st.write(f"Status: {row['status']}")

                if row["status"] != "Pago":

                    valor_baixa = st.number_input(
                        f"Valor para baixa ID {row['id']}",
                        min_value=0.0,
                        max_value=float(row["saldo_aberto"]),
                        key=f"baixa_{row['id']}"
                    )

                    if st.button(f"Dar Baixa ID {row['id']}"):

                        novo_pago = row["valor_pago"] + valor_baixa

                        if novo_pago >= row["valor_total"]:
                            status = "Pago"
                            data_pagamento = str(datetime.today().date())
                        else:
                            status = "Aberto"
                            data_pagamento = None

                        executar("""
                        UPDATE titulos
                        SET valor_pago=?, status=?, data_pagamento=?
                        WHERE id=?
                        """,(novo_pago,status,data_pagamento,row["id"]))

                        st.success("Baixa realizada!")
                        st.rerun()

        # EXPORTAÇÃO
        st.subheader("📤 Exportar Dados")

        export_df = df.copy()
        excel_file = "financeiro_exportado.xlsx"
        export_df.to_excel(excel_file,index=False)

        with open(excel_file,"rb") as f:
            st.download_button(
                "⬇ Baixar Excel",
                f,
                file_name="financeiro.xlsx"
            )

# =========================
# FLUXO FUTURO
# =========================
with tabs[3]:

    if df.empty:
        st.info("Sem dados.")
    else:

        df["data_vencimento"] = pd.to_datetime(df["data_vencimento"])
        df["saldo_aberto"] = df["valor_total"] - df["valor_pago"]

        futuro = df[df["status"]!="Pago"].copy()

        futuro["valor_ajustado"] = np.where(
            futuro["tipo"]=="Pagar",
            -futuro["saldo_aberto"],
            futuro["saldo_aberto"]
        )

        futuro = futuro.sort_values("data_vencimento")
        futuro["saldo_projetado"] = futuro["valor_ajustado"].cumsum()

        chart = alt.Chart(futuro).mark_line(point=True).encode(
            x="data_vencimento:T",
            y="saldo_projetado:Q",
            tooltip=["descricao","saldo_aberto","data_vencimento"]
        ).properties(height=400)

        st.altair_chart(chart,use_container_width=True)
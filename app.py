import streamlit as st
import pandas as pd
import sqlite3

# ---------- DB CONNECTION ----------
conn = sqlite3.connect("campuseats.db", check_same_thread=False)

def query(sql):
    return pd.read_sql_query(sql, conn)

# ---------- PAGE CONFIG ----------
st.set_page_config(page_title="CampusEats BI Dashboard", layout="wide")

st.title("🍔 CampusEats Business Intelligence Dashboard")

# ---------- LOAD DATA ----------
customers = query("SELECT * FROM customers")
orders = query("SELECT * FROM orders")
products = query("SELECT * FROM products")
categories = query("SELECT * FROM categories")

# ---------- KPIs ----------
col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Customers", len(customers))
col2.metric("Total Orders", len(orders))
col3.metric("Total Products", len(products))
col4.metric("Total Categories", len(categories))

st.divider()

# ---------- TABS ----------
tab1, tab2, tab3 = st.tabs(["Customers", "Orders", "Products"])

with tab1:
    st.subheader("Customers Data")
    st.dataframe(customers)

with tab2:
    st.subheader("Orders Data")
    st.dataframe(orders)

with tab3:
    st.subheader("Products Data")
    st.dataframe(products)

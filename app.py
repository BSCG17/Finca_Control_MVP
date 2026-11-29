import os
from datetime import date, datetime
from decimal import Decimal
import streamlit as st
import pandas as pd
from supabase import create_client, Client
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="Finca Control", page_icon="🌱", layout="wide")

st.markdown("""
<style>
.stApp {background: #f5f7f3;}
[data-testid="stSidebar"] {background: #173f35;}
[data-testid="stSidebar"] * {color: #f4fff7 !important;}
.hero {background:linear-gradient(120deg,#173f35,#287653);padding:24px 28px;border-radius:18px;color:white;margin-bottom:18px}
.hero h1 {margin:0;color:white}
.hero p {margin:6px 0 0;color:#d9eee1}
.metric {background:white;padding:16px;border-radius:14px;border:1px solid #e4eae3}
.small {color:#64756b;font-size:13px}
</style>
""", unsafe_allow_html=True)

URL = st.secrets.get("SUPABASE_URL", os.getenv("SUPABASE_URL", ""))
KEY = st.secrets.get("SUPABASE_ANON_KEY", os.getenv("SUPABASE_ANON_KEY", ""))

def money(v):
    try:
        return "$ " + f"{float(v):,.0f}".replace(",", ".")
    except Exception:
        return "$ 0"

def get_client():
    if not URL or not KEY:
        return None
    return create_client(URL, KEY)

def logout():
    st.session_state.pop("access_token", None)
    st.session_state.pop("user_email", None)
    st.rerun()

def login_screen():
    st.markdown('<div class="hero"><h1>🌱 FINCA CONTROL</h1><p>Administración compartida de tu plantación de plátano · COP</p></div>', unsafe_allow_html=True)
    st.subheader("Acceso de socios")
    st.caption("Cada una de las cuatro personas debe tener su propio usuario. Los datos se comparten en la misma finca.")
    with st.form("login"):
        email = st.text_input("Correo electrónico")
        password = st.text_input("Contraseña", type="password")
        submitted = st.form_submit_button("Ingresar", use_container_width=True)
    if submitted:
        try:
            result = supabase.auth.sign_in_with_password({"email": email, "password": password})
            st.session_state["access_token"] = result.session.access_token
            st.session_state["user_email"] = result.user.email
            st.rerun()
        except Exception as e:
            st.error("No se pudo iniciar sesión. Revisa el correo y la contraseña.")
            st.caption(str(e))
    st.info("El administrador crea los cuatro usuarios desde Supabase → Authentication → Users → Add user.")

supabase = get_client()
if supabase is None:
    st.error("Falta configurar Supabase. Sigue el archivo README incluido en el proyecto.")
    st.stop()

if "access_token" not in st.session_state:
    login_screen()
    st.stop()

# Restore authenticated client session on each Streamlit rerun
try:
    supabase.auth.set_session(st.session_state["access_token"], "")
except Exception:
    pass

# Use a client carrying the user's JWT so database Row Level Security applies.
try:
    supabase.postgrest.auth(st.session_state["access_token"])
except Exception:
    pass

def rows(table, order="created_at", desc=True):
    return supabase.table(table).select("*").order(order, desc=desc).execute().data or []

def add_row(table, payload):
    payload["created_by"] = st.session_state.get("user_email", "socio")
    supabase.table(table).insert(payload).execute()

st_autorefresh(interval=5000, key="finca_refresh")

with st.sidebar:
    st.markdown("## 🌱 Finca Control")
    st.caption("Plantación de plátano · 3–5 hectáreas")
    page = st.radio("MENÚ", [
        "Dashboard", "Gastos y compras", "Aportaciones", "Trabajadores y jornales",
        "Inventario", "Facturas y recibos", "Ingresos y ventas", "Producción y cosecha"
    ])
    st.divider()
    st.caption("Sesión iniciada")
    st.write(st.session_state.get("user_email", ""))
    st.caption("Sincronización automática cada 5 segundos")
    if st.button("Cerrar sesión", use_container_width=True):
        logout()

st.markdown('<div class="hero"><h1>🌱 FINCA CONTROL</h1><p>Gestión compartida de la plantación · Pesos colombianos (COP)</p></div>', unsafe_allow_html=True)

# Load core data
try:
    expenses = rows("expenses")
    contributions = rows("contributions")
    workers = rows("workers")
    inventory = rows("inventory")
    sales = rows("sales")
    harvests = rows("harvests")
    receipts = rows("receipts")
except Exception as e:
    st.error("No se pudieron leer los datos. Comprueba que ejecutaste supabase_schema.sql y configuraste las políticas RLS.")
    st.exception(e)
    st.stop()

expense_total = sum(float(x.get("total", 0) or 0) for x in expenses)
contrib_total = sum(float(x.get("amount", 0) or 0) for x in contributions)
sales_total = sum(float(x.get("total", 0) or 0) for x in sales)
balance = sales_total - expense_total

if page == "Dashboard":
    st.subheader("Resumen general")
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Gastos acumulados", money(expense_total))
    c2.metric("Aportaciones socios", money(contrib_total))
    c3.metric("Ingresos por ventas", money(sales_total))
    c4.metric("Resultado ventas − gastos", money(balance), delta=None)
    st.caption("Las cifras se actualizan automáticamente cuando cualquier socio registra información.")
    left,right = st.columns(2)
    with left:
        st.markdown("#### Gastos por categoría")
        if expenses:
            df = pd.DataFrame(expenses)
            chart = df.groupby("category")["total"].sum().sort_values(ascending=False)
            st.bar_chart(chart)
        else:
            st.info("Todavía no hay gastos registrados.")
    with right:
        st.markdown("#### Actividad reciente")
        recent = sorted(expenses + contributions + sales, key=lambda x: x.get("created_at",""), reverse=True)[:8]
        if recent:
            st.dataframe(pd.DataFrame(recent), use_container_width=True, hide_index=True)
        else:
            st.info("Los movimientos aparecerán aquí.")
    st.markdown("#### Indicadores del cultivo")
    a,b,c = st.columns(3)
    a.metric("Registros de gastos", len(expenses))
    b.metric("Productos en inventario", len(inventory))
    c.metric("Registros de cosecha", len(harvests))

elif page == "Gastos y compras":
    st.subheader("Registrar gasto o compra")
    with st.form("expense_form", clear_on_submit=True):
        col1,col2 = st.columns(2)
        with col1:
            spent_on = st.date_input("Fecha", value=date.today())
            category = st.selectbox("Categoría", ["Preparación del terreno","Semillas y plántulas","Fertilizantes","Agroquímicos","Mano de obra","Transporte","Maquinaria y herramientas","Riego","Otros"])
            description = st.text_input("Descripción", placeholder="Ej. Compra de abono orgánico")
            supplier = st.text_input("Proveedor")
        with col2:
            quantity = st.number_input("Cantidad", min_value=0.0, step=1.0)
            unit = st.text_input("Unidad", placeholder="sacos, jornales, litros...")
            unit_price = st.number_input("Precio unitario (COP)", min_value=0.0, step=1000.0)
            paid_by = st.text_input("Pagado por (socio)")
        notes = st.text_area("Observaciones")
        total = quantity * unit_price
        st.write("**Total:**", money(total))
        ok = st.form_submit_button("Guardar gasto", use_container_width=True)
    if ok:
        if not description.strip() or total <= 0:
            st.warning("Añade una descripción y un importe mayor que cero.")
        else:
            add_row("expenses", {"spent_on":str(spent_on),"category":category,"description":description,"supplier":supplier,"quantity":quantity,"unit":unit,"unit_price":unit_price,"total":total,"paid_by":paid_by,"notes":notes})
            st.success("Gasto guardado y compartido.")
            st.rerun()
    st.divider()
    st.markdown("#### Historial de gastos")
    st.dataframe(pd.DataFrame(expenses), use_container_width=True, hide_index=True) if expenses else st.info("Sin registros todavía.")

elif page == "Aportaciones":
    st.subheader("Aportaciones de los socios")
    with st.form("contribution_form", clear_on_submit=True):
        col1,col2 = st.columns(2)
        with col1:
            partner = st.text_input("Nombre del socio")
            amount = st.number_input("Importe aportado (COP)", min_value=0.0, step=10000.0)
        with col2:
            contributed_on = st.date_input("Fecha", value=date.today())
            method = st.selectbox("Forma de aportación", ["Efectivo","Transferencia","Consignación","Otro"])
        reference = st.text_input("Referencia / comprobante")
        notes = st.text_area("Observaciones")
        ok = st.form_submit_button("Registrar aportación", use_container_width=True)
    if ok:
        if not partner.strip() or amount <= 0:
            st.warning("Indica el socio y un importe válido.")
        else:
            add_row("contributions", {"partner":partner,"amount":amount,"contributed_on":str(contributed_on),"method":method,"reference":reference,"notes":notes})
            st.success("Aportación registrada.")
            st.rerun()
    st.markdown("#### Total aportado por socio")
    if contributions:
        df = pd.DataFrame(contributions)
        st.dataframe(df.groupby("partner",as_index=False)["amount"].sum(), use_container_width=True, hide_index=True)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else: st.info("Todavía no hay aportaciones.")

elif page == "Trabajadores y jornales":
    st.subheader("Registrar trabajador o jornal")
    with st.form("worker_form", clear_on_submit=True):
        col1,col2 = st.columns(2)
        with col1:
            worker = st.text_input("Nombre del trabajador")
            work_date = st.date_input("Fecha del trabajo", value=date.today())
            task = st.text_input("Labor realizada", placeholder="Ej. Limpieza, deshoje, siembra")
        with col2:
            days = st.number_input("Jornales / días", min_value=0.0, step=0.5)
            daily_rate = st.number_input("Valor por jornal (COP)", min_value=0.0, step=1000.0)
            paid = st.selectbox("Estado", ["Pendiente","Pagado"])
        total = days*daily_rate
        st.write("**Total:**", money(total))
        ok = st.form_submit_button("Guardar jornal", use_container_width=True)
    if ok:
        if not worker.strip() or total <= 0: st.warning("Completa trabajador y valor.")
        else:
            add_row("workers", {"worker":worker,"work_date":str(work_date),"task":task,"days":days,"daily_rate":daily_rate,"total":total,"status":paid})
            st.success("Jornal registrado."); st.rerun()
    st.dataframe(pd.DataFrame(workers), use_container_width=True, hide_index=True) if workers else st.info("Sin jornales.")

elif page == "Inventario":
    st.subheader("Inventario de insumos")
    with st.form("inventory_form", clear_on_submit=True):
        col1,col2 = st.columns(2)
        with col1:
            product = st.text_input("Producto / insumo")
            category = st.selectbox("Tipo", ["Semillas y plántulas","Fertilizantes","Agroquímicos","Herramientas","Combustible","Otros"])
            quantity = st.number_input("Cantidad disponible", min_value=0.0, step=1.0)
        with col2:
            unit = st.text_input("Unidad", placeholder="sacos, unidades, litros")
            min_stock = st.number_input("Stock mínimo", min_value=0.0, step=1.0)
            location = st.text_input("Ubicación")
        notes = st.text_area("Notas")
        ok = st.form_submit_button("Guardar producto", use_container_width=True)
    if ok:
        if not product.strip(): st.warning("Escribe el nombre del producto.")
        else:
            add_row("inventory", {"product":product,"category":category,"quantity":quantity,"unit":unit,"min_stock":min_stock,"location":location,"notes":notes})
            st.success("Producto guardado."); st.rerun()
    if inventory:
        df = pd.DataFrame(inventory)
        st.dataframe(df, use_container_width=True, hide_index=True)
        low = [x for x in inventory if float(x.get("quantity",0)) <= float(x.get("min_stock",0))]
        if low: st.warning("Stock bajo: " + ", ".join(x["product"] for x in low))
    else: st.info("Inventario vacío.")

elif page == "Facturas y recibos":
    st.subheader("Registro de facturas y recibos")
    st.info("En esta primera versión se registra la referencia del documento. La carga de archivos requiere crear un bucket privado en Supabase Storage; está prevista como siguiente mejora.")
    with st.form("receipt_form", clear_on_submit=True):
        col1,col2 = st.columns(2)
        with col1:
            doc_date = st.date_input("Fecha del documento", value=date.today())
            doc_type = st.selectbox("Tipo", ["Factura","Recibo","Comprobante de transferencia","Otro"])
            number = st.text_input("Número / referencia")
        with col2:
            amount = st.number_input("Importe (COP)", min_value=0.0, step=1000.0)
            related = st.selectbox("Relacionado con", ["Gasto","Aportación","Venta","Otro"])
            issuer = st.text_input("Emisor / establecimiento")
        notes = st.text_area("Notas")
        ok = st.form_submit_button("Guardar documento", use_container_width=True)
    if ok:
        add_row("receipts", {"doc_date":str(doc_date),"doc_type":doc_type,"number":number,"amount":amount,"related":related,"issuer":issuer,"notes":notes})
        st.success("Documento registrado."); st.rerun()
    st.dataframe(pd.DataFrame(receipts), use_container_width=True, hide_index=True) if receipts else st.info("Sin documentos.")

elif page == "Ingresos y ventas":
    st.subheader("Registrar ingreso o venta")
    with st.form("sale_form", clear_on_submit=True):
        col1,col2 = st.columns(2)
        with col1:
            sale_date = st.date_input("Fecha de venta", value=date.today())
            buyer = st.text_input("Comprador")
            product = st.text_input("Producto", value="Plátano")
        with col2:
            quantity = st.number_input("Cantidad vendida", min_value=0.0, step=1.0)
            unit = st.text_input("Unidad", value="kg")
            unit_price = st.number_input("Precio por unidad (COP)", min_value=0.0, step=100.0)
        total = quantity*unit_price
        st.write("**Total venta:**", money(total))
        notes = st.text_area("Observaciones")
        ok = st.form_submit_button("Guardar venta", use_container_width=True)
    if ok:
        if total <= 0: st.warning("Introduce cantidad y precio.")
        else:
            add_row("sales", {"sale_date":str(sale_date),"buyer":buyer,"product":product,"quantity":quantity,"unit":unit,"unit_price":unit_price,"total":total,"notes":notes})
            st.success("Venta registrada."); st.rerun()
    st.dataframe(pd.DataFrame(sales), use_container_width=True, hide_index=True) if sales else st.info("Sin ventas.")

elif page == "Producción y cosecha":
    st.subheader("Producción y cosecha")
    with st.form("harvest_form", clear_on_submit=True):
        col1,col2 = st.columns(2)
        with col1:
            harvest_date = st.date_input("Fecha de cosecha", value=date.today())
            plot = st.text_input("Lote / parcela")
            quality = st.selectbox("Calidad", ["Primera","Segunda","Tercera","Mixta"])
        with col2:
            quantity = st.number_input("Cantidad cosechada", min_value=0.0, step=1.0)
            unit = st.selectbox("Unidad", ["kg","toneladas","racimos","cajas"])
            rejected = st.number_input("Cantidad descartada", min_value=0.0, step=1.0)
        notes = st.text_area("Observaciones")
        ok = st.form_submit_button("Registrar cosecha", use_container_width=True)
    if ok:
        if quantity <= 0: st.warning("Introduce una cantidad cosechada.")
        else:
            add_row("harvests", {"harvest_date":str(harvest_date),"plot":plot,"quality":quality,"quantity":quantity,"unit":unit,"rejected":rejected,"notes":notes})
            st.success("Cosecha registrada."); st.rerun()
    st.dataframe(pd.DataFrame(harvests), use_container_width=True, hide_index=True) if harvests else st.info("Sin cosechas.")

st.divider()
st.caption("Finca Control · Primera versión MVP · Datos compartidos mediante Supabase. Exporta copias de seguridad periódicas.")

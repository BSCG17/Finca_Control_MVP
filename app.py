import os
from datetime import date, datetime
from io import BytesIO
import streamlit as st
import pandas as pd
from supabase import create_client
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="Finca Control 2.0", page_icon="🍌", layout="wide")
st.markdown("""
<style>
:root{
  color-scheme: light dark;
  --fc-bg:#f4f7f2;
  --fc-card:#ffffff;
  --fc-border:#e1e9df;
  --fc-text:#1b2b24;
  --fc-muted:#5b6b63;
}
@media (prefers-color-scheme: dark){
  :root{
    --fc-bg:#0f1a15;
    --fc-card:#1b2a23;
    --fc-border:#2d4136;
    --fc-text:#e8f3ec;
    --fc-muted:#a9bdb1;
  }
}
.stApp{background:var(--fc-bg)!important}
[data-testid="stSidebar"]{background:#173f35!important}
[data-testid="stSidebar"] *{color:#f4fff7!important}
@media (min-width: 992px){
  [data-testid="stSidebar"][aria-expanded="true"]{min-width:393px!important;width:393px!important}
}
.hero{background:linear-gradient(120deg,#173f35,#287653);padding:22px 26px;border-radius:17px;color:white;margin-bottom:16px}
.hero h1{margin:0;color:white}
.hero p{margin:5px 0 0;color:#d9eee1}
div[data-testid="stMetric"]{
  background:var(--fc-card);
  border:1px solid var(--fc-border);
  padding:12px;border-radius:12px;
  color:var(--fc-text);
}
div[data-testid="stMetric"] label,
div[data-testid="stMetric"] [data-testid="stMetricLabel"]{color:var(--fc-muted)!important}
div[data-testid="stMetric"] [data-testid="stMetricValue"]{color:var(--fc-text)!important}
</style>
""", unsafe_allow_html=True)

URL=st.secrets.get("SUPABASE_URL",os.getenv("SUPABASE_URL",""))
KEY=st.secrets.get("SUPABASE_ANON_KEY",os.getenv("SUPABASE_ANON_KEY",""))
BUCKET="finca-comprobantes"
REFRESH_SECONDS=300   # actualización automática de la pantalla (5 minutos)
CACHE_TTL=240         # los datos se guardan en caché 4 min: menos consultas a Supabase

def money(v):
    try:return "$ "+f"{float(v):,.0f}".replace(",","X").replace(".",",").replace("X",".")
    except:return "$ 0"

def db():
    if not (URL and KEY): return None
    if "sb_client" not in st.session_state:
        st.session_state["sb_client"]=create_client(URL,KEY)
    return st.session_state["sb_client"]

def logout():
    for k in ["access_token","refresh_token","user_email","user_id","role","sb_client"]: st.session_state.pop(k,None)
    st.rerun()

def login():
    st.markdown('<div class="hero"><h1>🍌 FINCA CONTROL 2.0</h1><p>Administración agrícola y financiera compartida · COP</p></div>',unsafe_allow_html=True)
    st.subheader("Acceso de socios")
    with st.form("login"):
        email=st.text_input("Correo electrónico")
        password=st.text_input("Contraseña",type="password")
        go=st.form_submit_button("Ingresar",use_container_width=True)
    if go:
        try:
            r=supabase.auth.sign_in_with_password({"email":email,"password":password})
            st.session_state.update(access_token=r.session.access_token,refresh_token=r.session.refresh_token,
                                    user_email=r.user.email,user_id=str(r.user.id))
            st.rerun()
        except Exception: st.error("No se pudo iniciar sesión. Comprueba tus credenciales.")
    st.caption("Cada socio debe entrar con su propia cuenta.")

supabase=db()
if not supabase:
    st.error("Faltan SUPABASE_URL y SUPABASE_ANON_KEY en los Secrets del hosting."); st.stop()
if "access_token" not in st.session_state:
    login(); st.stop()
try:
    supabase.auth.set_session(st.session_state["access_token"],st.session_state["refresh_token"])
    session=supabase.auth.get_session()
    if session and session.access_token:
        st.session_state["access_token"]=session.access_token
        st.session_state["refresh_token"]=session.refresh_token
    supabase.postgrest.auth(st.session_state["access_token"])
except Exception:
    logout()

@st.cache_data(ttl=CACHE_TTL,show_spinner=False)
def load_table(table,user_id,_client):
    # _client lleva guion bajo para que Streamlit no intente "hashearlo".
    # Algunas tablas usan updated_at/changed_at y otras created_at; evitamos
    # asumir una columna común para no romper la carga.
    return _client.table(table).select("*").execute().data or []
def select(table,order=None,desc=True):
    return load_table(table,st.session_state["user_id"],supabase)
def insert(table,data):
    data["created_by"]=st.session_state["user_id"]
    supabase.table(table).insert(data).execute()
    st.cache_data.clear()
def update(table,rid,data):
    data["updated_by"]=st.session_state["user_id"]
    supabase.table(table).update(data).eq("id",rid).execute()
    st.cache_data.clear()
def delete(table,rid):
    supabase.table(table).delete().eq("id",rid).execute()
    st.cache_data.clear()
def admin():
    return st.session_state.get("role")=="admin"

if "role" not in st.session_state:
    try:
        roles=supabase.table("user_roles").select("role").eq("user_id",st.session_state["user_id"]).execute().data
        st.session_state["role"]=roles[0]["role"] if roles else "partner"
    except Exception:
        st.error("Falta aplicar la migración SQL de Finca Control 2.0. No continúes registrando cambios hasta ejecutarla.")
        st.stop()

# Auto-refresh cada 5 min + datos en caché; el botón "Actualizar ahora" fuerza la recarga.
st_autorefresh(interval=REFRESH_SECONDS*1000,key="fc2_refresh")
tables=["expenses","contributions","workers","inventory","sales","harvests","receipts","partner_shares","audit_log","farm_config"]
try:
    data={t:select(t) for t in tables}
except Exception as e:
    st.error("No se pudieron cargar las tablas de la versión 2.0. Ejecuta primero migration_v2.sql.")
    st.exception(e); st.stop()
expenses=data["expenses"]; contributions=data["contributions"]; workers=data["workers"]
inventory=data["inventory"]; sales=data["sales"]; harvests=data["harvests"]
receipts=data["receipts"]; shares=data["partner_shares"]; farm_config=data["farm_config"]

def frame(rows):
    return pd.DataFrame(rows) if rows else pd.DataFrame()
def excel_bytes(sheets):
    out=BytesIO()
    with pd.ExcelWriter(out,engine="openpyxl") as writer:
        for name,rows in sheets.items():
            df=frame(rows)
            if df.empty: df=pd.DataFrame({"Información":["Sin registros"]})
            df.to_excel(writer,index=False,sheet_name=name[:31])
    return out.getvalue()
def period_filter(rows,field,start,end):
    return [r for r in rows if r.get(field) and start<=str(r[field])[:10]<=end]

with st.sidebar:
    st.markdown("## 🍌 FINCA CONTROL")
    st.caption("Plantación de plátano · 3–5 ha")
    menu=[ "Dashboard","Gastos y compras","Aportaciones","Trabajadores y jornales","Inventario",
          "Facturas y recibos","Ingresos y ventas","Producción y cosecha","Gestión de registros",
          "Socios y balances","Informes","Auditoría"]
    if admin(): menu.append("Administración")
    page=st.radio("MENÚ",menu)
    st.divider(); st.caption(st.session_state["user_email"])
    st.caption(f"Actualización automática cada {REFRESH_SECONDS//60} minutos")
    if st.button("🔄 Actualizar ahora",use_container_width=True):
        st.cache_data.clear(); st.rerun()
    if st.button("Cerrar sesión",use_container_width=True): logout()

st.markdown('<div class="hero"><h1>🍌 FINCA CONTROL 2.0</h1><p>Control de inversión, gastos, producción y rentabilidad · Pesos colombianos</p></div>',unsafe_allow_html=True)
cost_exp=sum(float(x.get("total") or 0) for x in expenses)
cost_workers=sum(float(x.get("total") or 0) for x in workers)
sales_total=sum(float(x.get("total") or 0) for x in sales)
contrib_total=sum(float(x.get("amount") or 0) for x in contributions)

if page=="Dashboard":
    st.subheader("Resumen de la finca")
    a,b,c,d=st.columns(4)
    a.metric("Gastos registrados",money(cost_exp))
    b.metric("Aportaciones",money(contrib_total))
    c.metric("Ventas",money(sales_total))
    d.metric("Resultado ventas − gastos",money(sales_total-cost_exp-cost_workers))
    l,r=st.columns(2)
    with l:
        st.markdown("#### Gastos por categoría")
        if expenses: st.bar_chart(pd.DataFrame(expenses).groupby("category")["total"].sum())
        else: st.info("Aún no hay gastos.")
    with r:
        st.markdown("#### Últimos movimientos")
        recent=sorted(expenses+contributions+sales,key=lambda x:x.get("created_at") or "",reverse=True)[:10]
        if recent:
            st.dataframe(frame(recent),use_container_width=True,hide_index=True)
        else:
            st.info("Sin movimientos.")
    st.caption("Nota: el resultado incluye los jornales registrados aparte. No dupliques esos mismos jornales también como gastos.")

elif page=="Gastos y compras":
    st.subheader("Registrar gasto o compra")
    with st.form("expense_add",clear_on_submit=True):
        x1,x2=st.columns(2)
        with x1:
            f=st.date_input("Fecha",date.today()); cat=st.selectbox("Categoría",["Preparación del terreno","Semillas y plántulas","Fertilizantes","Agroquímicos","Mano de obra","Transporte","Maquinaria y herramientas","Riego","Otros"])
            desc=st.text_input("Descripción"); supplier=st.text_input("Proveedor")
        with x2:
            qty=st.number_input("Cantidad",min_value=0.0); unit=st.text_input("Unidad")
            price=st.number_input("Precio unitario COP",min_value=0.0,step=1000.0)
            payer=st.text_input("Pagado por (nombre del socio o Caja común)")
        notes=st.text_area("Observaciones"); st.write("**Total:**",money(qty*price))
        ok=st.form_submit_button("Guardar gasto",use_container_width=True)
    if ok:
        if not desc.strip() or qty*price<=0: st.warning("Completa descripción e importe.")
        else:
            insert("expenses",{"spent_on":str(f),"category":cat,"description":desc,"supplier":supplier,"quantity":qty,"unit":unit,"unit_price":price,"total":qty*price,"paid_by":payer,"notes":notes})
            st.success("Gasto guardado."); st.rerun()
    st.divider(); st.markdown("#### Historial y edición")
    st.download_button("⬇️ Exportar gastos a Excel",excel_bytes({"Gastos":expenses}),"finca_gastos.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    if expenses:
        st.dataframe(frame(expenses),use_container_width=True,hide_index=True)
        choices={f'{r["spent_on"]} · {r["description"]} · {money(r["total"])}':r for r in expenses}
        label=st.selectbox("Selecciona un gasto para modificar",list(choices))
        rec=choices[label]
        with st.form("expense_edit"):
            desc2=st.text_input("Descripción",rec.get("description","")); total2=st.number_input("Total COP",min_value=0.0,value=float(rec.get("total") or 0),step=1000.0)
            payer2=st.text_input("Pagado por",rec.get("paid_by") or ""); note2=st.text_area("Observaciones",rec.get("notes") or "")
            save=st.form_submit_button("Guardar cambios")
        if save:
            update("expenses",rec["id"],{"description":desc2,"total":total2,"paid_by":payer2,"notes":note2})
            st.success("Modificación guardada y auditada."); st.rerun()
        if admin():
            with st.expander("Eliminar gasto (solo administrador)"):
                confirm=st.checkbox("Confirmo que deseo eliminar este gasto")
                if st.button("Eliminar gasto seleccionado",disabled=not confirm):
                    delete("expenses",rec["id"]); st.success("Eliminado. La auditoría conserva el evento."); st.rerun()
    else: st.info("No hay gastos registrados.")

elif page=="Aportaciones":
    st.subheader("Aportaciones de socios")
    with st.form("contrib_add",clear_on_submit=True):
        p=st.text_input("Socio"); amt=st.number_input("Importe COP",min_value=0.0,step=10000.0)
        dt=st.date_input("Fecha",date.today()); method=st.selectbox("Forma",["Efectivo","Transferencia","Consignación","Otro"])
        ref=st.text_input("Referencia"); note=st.text_area("Observaciones")
        ok=st.form_submit_button("Registrar aportación")
    if ok:
        if not p.strip() or amt<=0: st.warning("Indica socio e importe.")
        else: insert("contributions",{"partner":p,"amount":amt,"contributed_on":str(dt),"method":method,"reference":ref,"notes":note}); st.success("Aportación registrada."); st.rerun()
    if contributions:
        st.dataframe(frame(contributions),use_container_width=True,hide_index=True)
    else:
        st.info("Sin aportaciones.")

elif page=="Trabajadores y jornales":
    st.subheader("Trabajadores y jornales")
    with st.form("worker_add",clear_on_submit=True):
        worker=st.text_input("Trabajador"); dt=st.date_input("Fecha",date.today()); task=st.text_input("Labor")
        days=st.number_input("Jornales",min_value=0.0,step=.5); rate=st.number_input("Valor por jornal COP",min_value=0.0,step=1000.0)
        status=st.selectbox("Estado",["Pendiente","Pagado"]); ok=st.form_submit_button("Guardar jornal")
    if ok:
        if not worker.strip() or days*rate<=0: st.warning("Completa trabajador y valor.")
        else: insert("workers",{"worker":worker,"work_date":str(dt),"task":task,"days":days,"daily_rate":rate,"total":days*rate,"status":status}); st.success("Jornal guardado."); st.rerun()
    if workers:
        st.dataframe(frame(workers),use_container_width=True,hide_index=True)
    else:
        st.info("Sin jornales.")

elif page=="Inventario":
    st.subheader("Inventario de insumos")
    with st.form("inventory_add",clear_on_submit=True):
        prod=st.text_input("Producto"); cat=st.selectbox("Tipo",["Semillas y plántulas","Fertilizantes","Agroquímicos","Herramientas","Combustible","Otros"])
        qty=st.number_input("Cantidad",min_value=0.0); unit=st.text_input("Unidad"); minimum=st.number_input("Stock mínimo",min_value=0.0); loc=st.text_input("Ubicación")
        ok=st.form_submit_button("Guardar producto")
    if ok:
        if prod.strip(): insert("inventory",{"product":prod,"category":cat,"quantity":qty,"unit":unit,"min_stock":minimum,"location":loc}); st.success("Producto guardado."); st.rerun()
        else: st.warning("Escribe el nombre.")
    if inventory:
        st.dataframe(frame(inventory),use_container_width=True,hide_index=True)
    else:
        st.info("Inventario vacío.")
    low=[i for i in inventory if float(i.get("quantity") or 0)<=float(i.get("min_stock") or 0)]
    if low: st.warning("Stock bajo: "+", ".join(i["product"] for i in low))

elif page=="Facturas y recibos":
    st.subheader("Facturas, recibos y comprobantes")
    st.caption("Archivos privados en Supabase Storage. Los socios autenticados pueden abrirlos desde la aplicación.")
    with st.form("receipt_add",clear_on_submit=True):
        dt=st.date_input("Fecha documento",date.today()); typ=st.selectbox("Tipo",["Factura","Recibo","Comprobante de transferencia","Otro"])
        number=st.text_input("Número / referencia"); amount=st.number_input("Importe COP",min_value=0.0)
        issuer=st.text_input("Emisor / establecimiento"); related=st.selectbox("Relacionado con",["Gasto","Aportación","Venta","Otro"])
        notes=st.text_area("Notas"); file=st.file_uploader("Adjuntar fotografía o PDF",type=["pdf","png","jpg","jpeg","webp"])
        ok=st.form_submit_button("Guardar documento")
    if ok:
        path=None
        if file:
            path=f'{st.session_state["user_id"]}/{datetime.now().strftime("%Y%m%d%H%M%S%f")}_{file.name.replace(" ","_")}'
            try: supabase.storage.from_(BUCKET).upload(path,file.getvalue(),{"content-type":file.type,"upsert":"false"})
            except Exception as e: st.error("No se pudo subir el archivo. Comprueba el bucket privado y sus políticas."); st.stop()
        insert("receipts",{"doc_date":str(dt),"doc_type":typ,"number":number,"amount":amount,"related":related,"issuer":issuer,"notes":notes,"storage_path":path,"file_name":file.name if file else None})
        st.success("Documento guardado."); st.rerun()
    if receipts:
        st.dataframe(frame(receipts).drop(columns=["storage_path"],errors="ignore"),use_container_width=True,hide_index=True)
        with_file=[r for r in receipts if r.get("storage_path")]
        if with_file:
            file_opts={f'{r.get("doc_type")} · {r.get("file_name") or r.get("number") or r["id"]} · {str(r.get("id"))[:8]}':r for r in with_file}
            chosen_file=st.selectbox("Abrir un archivo adjunto",list(file_opts))
            if st.button("Generar enlace"):
                try:
                    signed=supabase.storage.from_(BUCKET).create_signed_url(file_opts[chosen_file]["storage_path"],300)
                    st.link_button("Abrir archivo (enlace válido 5 minutos)",signed["signedURL"])
                except Exception: st.warning("No se pudo generar el enlace. Comprueba permisos de Storage.")
    else: st.info("No hay documentos.")

elif page=="Ingresos y ventas":
    st.subheader("Ingresos y ventas")
    with st.form("sales_add",clear_on_submit=True):
        dt=st.date_input("Fecha",date.today()); buyer=st.text_input("Comprador"); prod=st.text_input("Producto",value="Plátano")
        qty=st.number_input("Cantidad",min_value=0.0); unit=st.selectbox("Unidad",["kg","toneladas","racimos","cajas"])
        price=st.number_input("Precio unitario COP",min_value=0.0); notes=st.text_area("Observaciones")
        ok=st.form_submit_button("Guardar venta")
    if ok:
        if qty*price<=0: st.warning("Cantidad y precio deben ser mayores que cero.")
        else: insert("sales",{"sale_date":str(dt),"buyer":buyer,"product":prod,"quantity":qty,"unit":unit,"unit_price":price,"total":qty*price,"notes":notes}); st.success("Venta guardada."); st.rerun()
    if sales:
        st.dataframe(frame(sales),use_container_width=True,hide_index=True)
    else:
        st.info("Sin ventas.")

elif page=="Producción y cosecha":
    st.subheader("Producción y cosecha")
    with st.form("harvest_add",clear_on_submit=True):
        dt=st.date_input("Fecha",date.today()); plot=st.text_input("Lote / parcela"); quality=st.selectbox("Calidad",["Primera","Segunda","Tercera","Mixta"])
        qty=st.number_input("Cantidad cosechada",min_value=0.0); unit=st.selectbox("Unidad",["kg","toneladas","racimos","cajas"])
        rejected=st.number_input("Cantidad descartada",min_value=0.0); notes=st.text_area("Observaciones")
        ok=st.form_submit_button("Registrar cosecha")
    if ok:
        if qty<=0: st.warning("Introduce cantidad.")
        else: insert("harvests",{"harvest_date":str(dt),"plot":plot,"quality":quality,"quantity":qty,"unit":unit,"rejected":rejected,"notes":notes}); st.success("Cosecha guardada."); st.rerun()
    if harvests:
        st.dataframe(frame(harvests),use_container_width=True,hide_index=True)
    else:
        st.info("Sin cosechas.")

elif page=="Gestión de registros":
    st.subheader("Edición y control de movimientos")
    st.caption("Los cambios quedan registrados automáticamente en Auditoría. La eliminación está reservada al administrador.")
    labels={"expenses":"Gastos","contributions":"Aportaciones","workers":"Jornales","inventory":"Inventario","receipts":"Facturas/recibos","sales":"Ventas","harvests":"Cosechas"}
    table_label=st.selectbox("Tipo de registro",list(labels.values()))
    table=next(k for k,v in labels.items() if v==table_label)
    records=data[table]
    if records:
        df=frame(records)
        protected=[c for c in ["id","created_at","created_by"] if c in df.columns]
        edited=st.data_editor(df,use_container_width=True,hide_index=True,num_rows="fixed",disabled=protected,key=f"edit_{table}")
        if st.button("Guardar cambios de esta tabla",key=f"save_{table}"):
            original={str(r["id"]):r for r in records}
            changed=0
            for row in edited.to_dict("records"):
                rid=str(row["id"]); old=original.get(rid,{})
                payload={k:(None if pd.isna(v) else v) for k,v in row.items() if k not in ["id","created_at","created_by","updated_by"] and str(v)!=str(old.get(k))}
                if payload:
                    update(table,rid,payload); changed+=1
            if changed: st.success(f"{changed} registro(s) actualizado(s) y auditado(s)."); st.rerun()
            else: st.info("No detecté cambios.")
        if admin():
            with st.expander("Eliminar un registro"):
                opts={f'{r.get("id")} · {r.get("description") or r.get("partner") or r.get("worker") or r.get("product") or r.get("number") or r.get("buyer") or "Registro"}':r for r in records}
                chosen=st.selectbox("Registro",list(opts),key=f"del_{table}")
                sure=st.checkbox("Confirmo la eliminación; quedará registrada en auditoría",key=f"confirm_{table}")
                if st.button("Eliminar definitivamente",disabled=not sure,key=f"delete_{table}"):
                    delete(table,opts[chosen]["id"]); st.success("Registro eliminado y evento auditado."); st.rerun()
    else: st.info("No hay registros en esta tabla.")

elif page=="Socios y balances":
    st.subheader("Balance individual de los socios")
    st.info("El porcentaje determina cómo se reparte el coste total. Se inicia con 25 % por socio y el administrador puede cambiarlo. Las aportaciones y los gastos pagados directamente se acreditan por separado.")
    names=sorted(set([r.get("partner","") for r in contributions]+[r.get("paid_by","") for r in expenses])); names=[n for n in names if n and n.lower()!="caja común"]
    if not names: names=["Socio 1","Socio 2","Socio 3","Socio 4"]
    sharemap={s["partner"]:float(s["share_percent"]) for s in shares}
    default_pct=100/len(names)
    total_project=cost_exp+cost_workers
    rows_out=[]
    for name in names:
        pct=sharemap.get(name,default_pct)
        cash=sum(float(r.get("amount") or 0) for r in contributions if r.get("partner")==name)
        paid=sum(float(r.get("total") or 0) for r in expenses if r.get("paid_by")==name)
        due=total_project*pct/100
        rows_out.append({"Socio":name,"Participación %":pct,"Aportaciones COP":cash,"Gastos pagados directamente COP":paid,"Total acreditado COP":cash+paid,"Parte del coste COP":due,"Saldo a favor / (pendiente) COP":cash+paid-due})
    st.dataframe(pd.DataFrame(rows_out),use_container_width=True,hide_index=True)
    st.caption("Saldo positivo = ha cubierto más que su parte estimada. Saldo negativo = tiene una aportación pendiente estimada. No equivale por sí solo a una deuda legal entre socios.")
    st.metric("Coste total considerado",money(total_project))

elif page=="Informes":
    st.subheader("Informes mensuales y anuales")
    today=date.today(); year=st.selectbox("Año",list(range(today.year-5,today.year+2)),index=5)
    month=st.selectbox("Mes",["Todo el año","Enero","Febrero","Marzo","Abril","Mayo","Junio","Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"])
    month_num=["Todo el año","Enero","Febrero","Marzo","Abril","Mayo","Junio","Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"].index(month)
    start=f"{year}-01-01" if month_num==0 else f"{year}-{month_num:02d}-01"
    end=f"{year}-12-31" if month_num==0 else f"{year}-{month_num:02d}-31"
    ex=period_filter(expenses,"spent_on",start,end); co=period_filter(contributions,"contributed_on",start,end)
    sa=period_filter(sales,"sale_date",start,end); ha=period_filter(harvests,"harvest_date",start,end)
    wo=period_filter(workers,"work_date",start,end)
    exsum=sum(float(x.get("total") or 0) for x in ex); sasum=sum(float(x.get("total") or 0) for x in sa)
    x,y,z=st.columns(3); x.metric("Gastos del periodo",money(exsum)); y.metric("Ventas del periodo",money(sasum)); z.metric("Resultado",money(sasum-exsum))
    st.markdown("#### Evolución mensual de gastos e ingresos")
    monthly=[]
    for m in range(1,13):
        key=f"{year}-{m:02d}"
        monthly.append({"Mes":key,"Gastos":sum(float(x.get("total") or 0) for x in expenses if str(x.get("spent_on","")).startswith(key)),
                        "Ventas":sum(float(x.get("total") or 0) for x in sales if str(x.get("sale_date","")).startswith(key))})
    st.line_chart(pd.DataFrame(monthly).set_index("Mes"))
    st.download_button("⬇️ Descargar informe Excel",excel_bytes({"Gastos":ex,"Aportaciones":co,"Jornales":wo,"Ventas":sa,"Cosechas":ha}),f"informe_finca_{year}_{month_num:02d}.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    # Unit conversion: do not infer bunches/boxes into kilograms.
    kg=sum(float(h["quantity"])*(1000 if h.get("unit")=="toneladas" else 1) for h in ha if h.get("unit") in ["kg","toneladas"])
    period_cost=exsum+sum(float(w.get("total") or 0) for w in wo)
    hectares=float(farm_config[0]["hectares"]) if farm_config else 4.0
    st.metric("Coste registrado por hectárea",money(period_cost/hectares))
    st.caption(f"Superficie configurada: {hectares:g} ha. El cálculo incluye gastos y jornales registrados en el periodo.")
    if kg>0:
        st.metric("Coste registrado por kg cosechado",money(period_cost/kg))
    else:
        st.info("Para calcular coste/kg, registra cosechas en kg o toneladas. Racimos y cajas no se convierten sin un peso real.")

elif page=="Auditoría":
    st.subheader("Registro de auditoría")
    st.caption("Historial automático de altas, modificaciones y eliminaciones. El registro lo genera la base de datos.")
    logs=data["audit_log"]
    if logs:
        st.dataframe(frame(logs),use_container_width=True,hide_index=True)
    else:
        st.info("Todavía no hay eventos auditados.")
    st.download_button("⬇️ Exportar auditoría",excel_bytes({"Auditoría":logs}),"auditoria_finca.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

elif page=="Administración" and admin():
    st.subheader("Configuración de socios y participaciones")
    current_hectares=float(farm_config[0]["hectares"]) if farm_config else 4.0
    with st.form("farm_area"):
        hectares=st.number_input("Superficie real de la finca (hectáreas)",min_value=0.1,max_value=1000.0,value=current_hectares,step=0.1)
        save_area=st.form_submit_button("Guardar superficie")
    if save_area:
        supabase.table("farm_config").upsert({"id":1,"hectares":hectares,"updated_by":st.session_state["user_id"]}).execute(); st.cache_data.clear()
        st.success("Superficie guardada."); st.rerun()
    st.warning("La suma de los porcentajes debe ser exactamente 100 %. Configura nombres y porcentajes acordados entre los cuatro socios.")
    existing={x["partner"]:x for x in shares}
    with st.form("share_setup"):
        for i in range(4):
            old=list(existing.values())[i] if i<len(existing) else {}
            n=st.text_input(f"Socio {i+1}",value=old.get("partner",f"Socio {i+1}"),key=f"pname{i}")
            pct=st.number_input(f"Participación {i+1} (%)",min_value=0.0,max_value=100.0,value=float(old.get("share_percent",25)),step=1.0,key=f"pshare{i}")
        save=st.form_submit_button("Guardar participaciones")
    if save:
        entries=[(st.session_state[f"pname{i}"].strip(),float(st.session_state[f"pshare{i}"])) for i in range(4)]
        if any(not n for n,p in entries) or abs(sum(p for n,p in entries)-100)>0.001: st.error("Completa los cuatro nombres y asegúrate de que sumen 100 %.")
        else:
            for n,pct in entries:
                supabase.table("partner_shares").upsert({"partner":n,"share_percent":pct,"updated_by":st.session_state["user_id"]},on_conflict="partner").execute()
            st.cache_data.clear()
            st.success("Participaciones guardadas."); st.rerun()
    st.divider()
    st.markdown("#### Exportación general")
    st.download_button("⬇️ Descargar todos los datos en Excel",excel_bytes({t:data[t] for t in ["expenses","contributions","workers","inventory","sales","harvests","receipts","audit_log"]}),"respaldo_finca_control.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.markdown("#### Permisos")
    st.write("Los socios pueden consultar, registrar y modificar datos. Solo el administrador puede eliminar registros y administrar participaciones.")
    st.caption("Para asignar administradores, sigue las instrucciones de migration_v2.sql.")

st.divider()
st.caption("Finca Control 2.0 · Supabase PostgreSQL + Storage · COP · Actualización automática cada 5 minutos")

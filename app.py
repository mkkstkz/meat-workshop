import os
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from supabase import create_client
from catalog import render_catalog
from users_tab import render_users
from purchases import render_purchases
from operations import render_production
from sales_tab import render_sales
from reports import render_expenses, render_reports
from payroll import render_payroll
from audit_tab import log_action, render_audit, build_backup_zip

logo_file = "logo.png" if os.path.exists("logo.png") else ("logo.jpg" if os.path.exists("logo.jpg") else None)

st.set_page_config(
    page_title="МУЖСКАЯ КУХНЯ — Учёт цеха (₸)",
    page_icon=logo_file if logo_file else "🔥",
    layout="wide"
)

new_id = "mfgmmfnbiopvqzpkxjel"
url = f"https://{new_id}.supabase.co"
key = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im1mZ21tZm5iaW9wdnF6cGt4amVsIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTc4NjQ2MDMsImV4cCI6MjExMzQ0MDYwM30.p9Jy02H5YkF7BsRQbVOVZph29vS0frmfecZdqXuW-48"
supabase = create_client(url, key)

if "user" not in st.session_state:
    st.session_state.user = None

if st.session_state.user is None:
    _, col_c, _ = st.columns([1, 1.3, 1])
    with col_c:
        if logo_file:
            _, img_c, _ = st.columns([1, 1.2, 1])
            img_c.image(logo_file, use_container_width=True)
        st.markdown("<h2 style='text-align: center;'>МУЖСКАЯ КУХНЯ — Учёт цеха (₸)</h2>", unsafe_allow_html=True)
        with st.form("login_form"):
            u_login = st.text_input("Логин")
            u_pass = st.text_input("Пароль", type="password")
            if st.form_submit_button("Войти", type="primary", use_container_width=True):
                res = supabase.table("app_users").select("*").eq("username", u_login.strip()).eq("password", u_pass.strip()).execute()
                if res.data:
                    st.session_state.user = res.data[0]
                    log_action(supabase, res.data[0], "Вход в систему", "Выполнен вход в программу")
                    st.rerun()
                else:
                    st.error("Неверный логин или пароль!")
    st.stop()

user = st.session_state.user
role_code = user["role"]
r_res = supabase.table("app_roles").select("*").eq("code", role_code).execute().data
role_obj = r_res[0] if r_res else {"name": role_code, "perms": {"stock": True}}
perms = role_obj.get("perms") or {}
if role_code == "admin":
    perms = {k: True for k in ["stock", "purchases", "production", "sales", "payroll", "expenses", "reports", "catalog", "users", "audit", "finance"]}

user["role"] = "admin" if perms.get("finance") else "staff"
fin_ok = bool(perms.get("finance"))

if role_code == "admin":
    c_logo, c1, c_bak, c2 = st.columns([0.7, 3.1, 1.2, 0.9])
else:
    c_logo, c1, c2 = st.columns([0.7, 3.8, 1])

if logo_file:
    c_logo.image(logo_file, width=85)
c1.title("МУЖСКАЯ КУХНЯ — Учёт цеха (₸)")
c1.caption(f"Сотрудник: **{user['full_name']}** | Роль: **{role_obj['name']}**")

if role_code == "admin":
    dt_kz = datetime.utcnow() + timedelta(hours=5)
    b_name = f"Muzhskaya_Kuhnya_{dt_kz.strftime('%Y-%m-%d_%H-%M')}.zip"
    c_bak.download_button(
        label="📥 Бэкап базы",
        data=build_backup_zip(supabase),
        file_name=b_name,
        mime="application/zip",
        use_container_width=True
    )

if c2.button("🚪 Выйти", use_container_width=True):
    st.session_state.user = None
    st.rerun()

nav = []
if perms.get("stock"):
    nav.append("📦 Склад")
if perms.get("purchases"):
    nav.append("➕ Приход сырья")
if perms.get("production"):
    nav.append("🏭 Производство")
if perms.get("sales"):
    nav.append("🚚 Реализация")
if perms.get("payroll"):
    nav.append("💵 Заработная плата")
if perms.get("expenses"):
    nav.append("💸 Доп. расходы")
if perms.get("reports"):
    nav.append("📊 Отчёты")
if perms.get("catalog"):
    nav.append("⚙️ Справочники")
if perms.get("users"):
    nav.append("👥 Пользователи")
if perms.get("audit"):
    nav.append("🕵️ Журнал действий")

if not nav:
    st.warning("Для вашей роли пока не открыт ни один раздел. Обратитесь к руководителю.")
    st.stop()

tabs = st.tabs(nav)
tm = {name: tabs[i] for i, name in enumerate(nav)}

items = supabase.table("items").select("*").order("name").execute().data or []
cps = supabase.table("counterparties").select("*").order("name").execute().data or []
batches = supabase.table("batches").select("*, items(name, unit, category, type)").gt("current_quantity", 0).order("expiry_date").execute().data or []

if "📦 Склад" in tm:
    with tm["📦 Склад"]:
        if st.button("🔄 Обновить остатки"):
            st.rerun()
        t1, t2, t3 = st.tabs(["🥩 Сырьё на складе", "🌭 Готовая продукция", "🗑️ Списание / Возврат"])

        with t1:
            rb = [b for b in batches if (b.get("items") or {}).get("type") == "raw"]
            if not rb:
                st.info("На складе пока нет сырья.")
            else:
                rows = []
                for b in rb:
                    r = {"Наименование": b["items"]["name"], "Категория": b["items"]["category"], "Партия": b["batch_number"], "Остаток": f"{float(b['current_quantity']):.3f} {b['items']['unit']}", "Годен до": b["expiry_date"]}
                    if fin_ok:
                        r["Цена (₸)"] = float(b["cost_price_kzt"])
                        r["Сумма (₸)"] = round(float(b["current_quantity"]) * float(b["cost_price_kzt"]), 2)
                    rows.append(r)
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        with t2:
            fb = [b for b in batches if (b.get("items") or {}).get("type") == "finished"]
            if not fb:
                st.info("На складе пока нет готовой продукции.")
            else:
                rows = []
                for b in fb:
                    r = {"Продукция": b["items"]["name"], "Категория": b["items"]["category"], "Партия": b["batch_number"], "Остаток": f"{float(b['current_quantity']):.3f} {b['items']['unit']}", "Годен до": b["expiry_date"]}
                    if fin_ok:
                        r["Себестоимость (₸)"] = float(b["cost_price_kzt"])
                        r["Сумма (₸)"] = round(float(b["current_quantity"]) * float(b["cost_price_kzt"]), 2)
                    rows.append(r)
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        with t3:
            if not batches:
                st.info("Нет партий для операции.")
            else:
                with st.form("wo_f", clear_on_submit=True):
                    op = st.selectbox("Операция", ["Списание брака / просрочки", "Возврат на склад"])
                    bo_map = {f"{b['items']['name']} | {b['batch_number']} | Ост: {b['current_quantity']} {b['items']['unit']}": b for b in batches}
                    sb = st.selectbox("Партия", list(bo_map.keys()))
                    qw = st.number_input("Количество", min_value=0.001, step=0.5, format="%.3f")
                    cm = st.text_input("Причина")
                    if st.form_submit_button("Провести", type="primary"):
                        bo = bo_map[sb]
                        cq = float(bo["current_quantity"])
                        if op.startswith("Списание") and qw > cq + 0.0001:
                            st.error("Больше остатка!")
                        else:
                            nq = round(cq - qw, 3) if op.startswith("Списание") else round(cq + qw, 3)
                            mt = "write_off" if op.startswith("Списание") else "return"
                            supabase.table("batches").update({"current_quantity": nq}).eq("id", bo["id"]).execute()
                            supabase.table("movements").insert({"movement_type": mt, "item_id": bo["item_id"], "batch_id": bo["id"], "quantity": qw, "price_kzt": float(bo["cost_price_kzt"]), "comment": f"[{user['full_name']}] {cm}"}).execute()
                            log_action(supabase, user, "Склад", f"{op}: {bo['items']['name']} ({qw} {bo['items']['unit']}) — {cm}")
                            st.success("Готово!")
                            st.rerun()

if "➕ Приход сырья" in tm:
    with tm["➕ Приход сырья"]:
        render_purchases(supabase, items, cps, user)

if "🏭 Производство" in tm:
    with tm["🏭 Производство"]:
        render_production(supabase, items, batches, user)

if "🚚 Реализация" in tm:
    with tm["🚚 Реализация"]:
        render_sales(supabase, batches, cps, user)

if "💵 Заработная плата" in tm:
    with tm["💵 Заработная плата"]:
        render_payroll(supabase, user)

if "💸 Доп. расходы" in tm:
    with tm["💸 Доп. расходы"]:
        render_expenses(supabase, user)

if "📊 Отчёты" in tm:
    with tm["📊 Отчёты"]:
        render_reports(supabase, batches)

if "⚙️ Справочники" in tm:
    with tm["⚙️ Справочники"]:
        render_catalog(supabase, items, cps)

if "👥 Пользователи" in tm:
    with tm["👥 Пользователи"]:
        render_users(supabase)

if "🕵️ Журнал действий" in tm:
    with tm["🕵️ Журнал действий"]:
        render_audit(supabase)

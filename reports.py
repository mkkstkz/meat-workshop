import streamlit as st
import pandas as pd
from datetime import datetime, timedelta, date

def render_sales(supabase, batches, cps, user):
    fin_ok = user.get("role") in ("admin", "accountant")
    t_ship, t_hist = st.tabs(["🚚 Оформить отгрузку / продажу", "📋 Журнал реализации"])

    with t_ship:
        sm = st.radio("Категория:", ["🌭 Готовая продукция", "🥩 Сырьё"], horizontal=True)
        tt = "finished" if sm.startswith("🌭") else "raw"
        sb_list = [b for b in batches if (b.get("items") or {}).get("type") == tt]
        custs = [c for c in cps if c["type"] in ("customer", "store")]
        if not sb_list:
            st.info("На складе нет остатков для отгрузки.")
        else:
            with st.form("sale_f", clear_on_submit=True):
                cmap = {"-- Розничный покупатель --": None}
                for c in custs:
                    cmap[f"{c['name']} ({'Точка' if c['type']=='store' else 'Клиент'})"] = c["id"]
                sc = st.selectbox("Покупатель / Точка", list(cmap.keys()))
                fbmap = {f"{b['items']['name']} | {b['batch_number']} | Ост: {b['current_quantity']} {b['items']['unit']}": b for b in sb_list}
                sfb = st.selectbox("Партия *", list(fbmap.keys()))
                c1, c2 = st.columns(2)
                sq = c1.number_input("Количество *", min_value=0.001, step=1.0, format="%.3f")
                sp = c2.number_input("Цена (₸) *", min_value=0.01, step=100.0, format="%.2f")
                scm = st.text_input("Комментарий / Накладная")
                if st.form_submit_button("💰 Провести отгрузку", type="primary"):
                    bo = fbmap[sfb]
                    cq = float(bo["current_quantity"])
                    if sq > cq + 0.0001:
                        st.error("Больше остатка!")
                    else:
                        supabase.table("batches").update({"current_quantity": round(cq - sq, 3)}).eq("id", bo["id"]).execute()
                        supabase.table("movements").insert({"movement_type": "sale", "item_id": bo["item_id"], "batch_id": bo["id"], "counterparty_id": cmap[sc], "quantity": sq, "price_kzt": sp, "comment": f"[{user['full_name']}] {scm}"}).execute()
                        st.success(f"Отгружено на {sq * sp:,.2f} ₸!")

    with t_hist:
        cd1, cd2 = st.columns(2)
        s_from = cd1.date_input("С даты:", value=datetime.now().date() - timedelta(days=30), key="sh_from")
        s_to = cd2.date_input("По дату:", value=datetime.now().date(), key="sh_to")
        sales_data = supabase.table("movements").select("*, items(name, unit), batches(batch_number, cost_price_kzt), counterparties(name)").eq("movement_type", "sale").gte("created_at", f"{s_from}T00:00:00").lte("created_at", f"{s_to}T23:59:59").order("created_at", desc=True).execute().data or []
        if not sales_data:
            st.info("За выбранный период отгрузок не было.")
        else:
            s_rows = []
            for x in sales_data:
                comm = x.get("comment") or ""
                author = comm.split("]")[0].replace("[", "") if comm.startswith("[") and "]" in comm else "—"
                q, pr = float(x["quantity"]), float(x["price_kzt"] or 0)
                b_info = x.get("batches") or {}
                row = {"Дата": x["created_at"][:16].replace("T", " "), "Покупатель": (x.get("counterparties") or {}).get("name") or "Розница", "Товар": (x.get("items") or {}).get("name", ""), "Партия": b_info.get("batch_number", "—"), "Кол-во": q, "Цена (₸)": pr, "Сумма (₸)": round(q * pr, 2), "Кто отгрузил": author}
                if fin_ok:
                    row["Прибыль (₸)"] = round((q * pr) - (q * float(b_info.get("cost_price_kzt") or 0)), 2)
                s_rows.append(row)
            st.dataframe(pd.DataFrame(s_rows), use_container_width=True, hide_index=True)

def render_expenses(supabase, user):
    st.subheader("💸 Расходы цеха и удержания по сотрудникам")
    exp_cats = supabase.table("expense_categories").select("name").order("name").execute().data or []
    cat_list = [x["name"] for x in exp_cats] if exp_cats else ["Прочие расходы"]
    emps = supabase.table("employees").select("*").order("full_name").execute().data or []

    t_list, t_emp_rep, t_add, t_edit = st.tabs(["📋 Общий журнал", "👷 По сотрудникам", "➕ Записать расход", "✏️ Изменить / Удалить"])

    with t_list:
        d1, d2 = st.columns(2)
        ef = d1.date_input("С даты:", value=datetime.now().date() - timedelta(days=30), key="exp_f")
        et = d2.date_input("По дату:", value=datetime.now().date(), key="exp_t")
        exps = supabase.table("expenses").select("*, employees(full_name, position)").gte("expense_date", str(ef)).lte("expense_date", str(et)).order("expense_date", desc=True).execute().data or []
        if not exps:
            st.info("За выбранный период расходов нет.")
        else:
            tot_all = sum(float(x["amount_kzt"]) for x in exps)
            tot_emp = sum(float(x["amount_kzt"]) for x in exps if x.get("employee_id"))
            m1, m2, m3 = st.columns(3)
            m1.metric("📉 Всего расходов", f"{tot_all:,.2f} ₸")
            m2.metric("🏢 Общие расходы", f"{(tot_all - tot_emp):,.2f} ₸")
            m3.metric("👷 На сотрудников", f"{tot_emp:,.2f} ₸")
            st.dataframe(pd.DataFrame([{"Дата": x["expense_date"], "На кого": f"👷 {x['employees']['full_name']}" if x.get("employees") else "🏢 Общие расходы", "Статья": x["category"], "Сумма (₸)": float(x["amount_kzt"]), "Комментарий": x.get("comment") or "—", "Кто записал": x.get("created_by") or "—"} for x in exps]), use_container_width=True, hide_index=True)

    with t_emp_rep:
        ed1, ed2 = st.columns(2)
        emf = ed1.date_input("С даты:", value=datetime.now().date() - timedelta(days=30), key="emf")
        emt = ed2.date_input("По дату:", value=datetime.now().date(), key="emt")
        emp_exps = supabase.table("expenses").select("*, employees(full_name, position)").not_.is_("employee_id", "null").gte("expense_date", str(emf)).lte("expense_date", str(emt)).order("expense_date", desc=True).execute().data or []
        if not emp_exps:
            st.info("Записей по сотрудникам нет.")
        else:
            st.dataframe(pd.DataFrame([{"Дата": x["expense_date"], "Сотрудник": (x.get("employees") or {}).get("full_name", "—"), "Должность": (x.get("employees") or {}).get("position", "—"), "Статья": x["category"], "Сумма (₸)": float(x["amount_kzt"]), "Комментарий": x.get("comment") or "—", "Кто записал": x.get("created_by") or "—"} for x in emp_exps]), use_container_width=True, hide_index=True)

    with t_add:
        with st.form("exp_form", clear_on_submit=True):
            e_date = st.date_input("Дата расхода", value=datetime.now().date())
            emp_opts = {"🏢 Общие расходы цеха (коммуналка, аренда, хоз.нужды)": None}
            for e in emps:
                if e.get("is_active", True):
                    emp_opts[f"👷 {e['full_name']} ({e['position']})"] = e["id"]
            sel_emp_lbl = st.selectbox("На кого отнести расход *", list(emp_opts.keys()))
            e_cat = st.selectbox("Статья расхода *", cat_list)
            e_sum = st.number_input("Сумма (₸) *", min_value=1.0, step=500.0, format="%.2f")
            e_comm = st.text_input("Комментарий *")
            if st.form_submit_button("💾 Сохранить запись", type="primary"):
                supabase.table("expenses").insert({"expense_date": str(e_date), "employee_id": emp_opts[sel_emp_lbl], "category": e_cat, "amount_kzt": e_sum, "comment": e_comm.strip(), "created_by": user["full_name"]}).execute()
                st.success(f"Запись на сумму {e_sum:,.2f} ₸ добавлена!")
                st.rerun()

    with t_edit:
        recent_exps = supabase.table("expenses").select("*, employees(full_name)").order("expense_date", desc=True).limit(100).execute().data or []
        if not recent_exps:
            st.info("Нет записей для изменения.")
        else:
            exp_map = {f"{x['expense_date']} | {(x.get('employees') or {}).get('full_name') or 'Общие'} | {x['category']} | {float(x['amount_kzt']):,.2f} ₸": x for x in recent_exps}
            eo = exp_map[st.selectbox("Выберите запись", list(exp_map.keys()))]
            with st.form("edit_exp_form"):
                cur_dt = date.fromisoformat(eo["expense_date"]) if eo.get("expense_date") else datetime.now().date()
                new_dt = st.date_input("Дата расхода", value=cur_dt)
                emp_opts = {"🏢 Общие расходы цеха": None}
                for e in emps:
                    emp_opts[f"👷 {e['full_name']} ({e['position']})"] = e["id"]
                cur_idx = next((idx_e for idx_e, val_id in enumerate(emp_opts.values()) if val_id == eo.get("employee_id")), 0)
                new_emp_lbl = st.selectbox("На кого отнести", list(emp_opts.keys()), index=cur_idx)
                all_cats = cat_list if eo["category"] in cat_list else [eo["category"]] + cat_list
                new_cat = st.selectbox("Статья расхода", all_cats, index=all_cats.index(eo["category"]))
                new_sum = st.number_input("Сумма (₸)", min_value=1.0, value=float(eo["amount_kzt"]), step=500.0, format="%.2f")
                new_comm = st.text_input("Комментарий", value=eo.get("comment") or "")
                b_sv, b_dl = st.columns(2)
                if b_sv.form_submit_button("💾 Сохранить", type="primary", use_container_width=True):
                    supabase.table("expenses").update({"expense_date": str(new_dt), "employee_id": emp_opts[new_emp_lbl], "category": new_cat, "amount_kzt": new_sum, "comment": new_comm.strip()}).eq("id", eo["id"]).execute()
                    st.rerun()
                if b_dl.form_submit_button("🗑️ Удалить", use_container_width=True):
                    supabase.table("expenses").delete().eq("id", eo["id"]).execute()
                    st.rerun()

def render_reports(supabase, batches):

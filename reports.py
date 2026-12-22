import streamlit as st
import pandas as pd
from datetime import datetime, timedelta, date
from sales_tab import parse_sale_meta

def render_expenses(supabase, user):
    st.subheader("💸 Расходы цеха и удержания по сотрудникам")
    exp_cats = supabase.table("expense_categories").select("name").order("name").execute().data or []
    cat_list = [x["name"] for x in exp_cats] if exp_cats else ["Прочие расходы"]
    emps = supabase.table("employees").select("*").order("full_name").execute().data or []
    t_list, t_add, t_edit = st.tabs(["📋 Журнал расходов", "➕ Записать расход", "✏️ Изменить / Удалить"])

    with t_list:
        d1, d2 = st.columns(2)
        ef = d1.date_input("С даты:", value=datetime.now().date() - timedelta(days=30), key="exp_f")
        et = d2.date_input("По дату:", value=datetime.now().date(), key="exp_t")
        exps = supabase.table("expenses").select("*, employees(full_name)").gte("expense_date", str(ef)).lte("expense_date", str(et)).order("expense_date", desc=True).execute().data or []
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

    with t_add:
        with st.form("exp_form", clear_on_submit=True):
            e_date = st.date_input("Дата расхода", value=datetime.now().date())
            emp_opts = {"🏢 Общие расходы цеха": None}
            for e in emps:
                if e.get("is_active", True):
                    emp_opts[f"👷 {e['full_name']} ({e['position']})"] = e["id"]
            sel_emp = st.selectbox("На кого отнести расход *", list(emp_opts.keys()))
            e_cat = st.selectbox("Статья расхода *", cat_list)
            e_sum = st.number_input("Сумма (₸) *", min_value=1.0, step=500.0, format="%.2f")
            e_comm = st.text_input("Комментарий *")
            if st.form_submit_button("💾 Сохранить", type="primary"):
                supabase.table("expenses").insert({"expense_date": str(e_date), "employee_id": emp_opts[sel_emp], "category": e_cat, "amount_kzt": e_sum, "comment": e_comm.strip(), "created_by": user["full_name"]}).execute()
                st.rerun()

    with t_edit:
        rec = supabase.table("expenses").select("*, employees(full_name)").order("expense_date", desc=True).limit(100).execute().data or []
        if not rec:
            st.info("Нет записей.")
        else:
            emap = {f"{x['expense_date']} | {(x.get('employees') or {}).get('full_name') or 'Общие'} | {x['category']} | {float(x['amount_kzt']):,.2f} ₸": x for x in rec}
            eo = emap[st.selectbox("Запись", list(emap.keys()))]
            with st.form("ed_exp_f"):
                ndt = st.date_input("Дата", value=date.fromisoformat(eo["expense_date"]) if eo.get("expense_date") else datetime.now().date())
                eopts = {"🏢 Общие расходы цеха": None}
                for e in emps:
                    eopts[f"👷 {e['full_name']} ({e['position']})"] = e["id"]
                cidx = next((idx for idx, vid in enumerate(eopts.values()) if vid == eo.get("employee_id")), 0)
                nemp = st.selectbox("На кого", list(eopts.keys()), index=cidx)
                acats = cat_list if eo["category"] in cat_list else [eo["category"]] + cat_list
                ncat = st.selectbox("Статья", acats, index=acats.index(eo["category"]))
                nsum = st.number_input("Сумма (₸)", min_value=1.0, value=float(eo["amount_kzt"]), step=500.0, format="%.2f")
                ncomm = st.text_input("Комментарий", value=eo.get("comment") or "")
                b1, b2 = st.columns(2)
                if b1.form_submit_button("💾 Сохранить", type="primary", use_container_width=True):
                    supabase.table("expenses").update({"expense_date": str(ndt), "employee_id": eopts[nemp], "category": ncat, "amount_kzt": nsum, "comment": ncomm.strip()}).eq("id", eo["id"]).execute()
                    st.rerun()
                if b2.form_submit_button("🗑️ Удалить", use_container_width=True):
                    supabase.table("expenses").delete().eq("id", eo["id"]).execute()
                    st.rerun()

def render_reports(supabase, batches):
    rv = sum(float(b["current_quantity"]) * float(b["cost_price_kzt"]) for b in batches if (b.get("items") or {}).get("type") == "raw")
    fv = sum(float(b["current_quantity"]) * float(b["cost_price_kzt"]) for b in batches if (b.get("items") or {}).get("type") == "finished")
    m1, m2 = st.columns(2)
    m1.metric("💰 Сырьё на складе", f"{rv:,.2f} ₸")
    m2.metric("🌭 Готовая продукция на складе", f"{fv:,.2f} ₸")
    st.divider()
    cd1, cd2 = st.columns(2)
    dfd = cd1.date_input("С:", value=datetime.now().date() - timedelta(days=30), key="rep_from")
    dtd = cd2.date_input("По:", value=datetime.now().date(), key="rep_to")

    mres = supabase.table("movements").select("*, items(name, unit), batches(cost_price_kzt)").gte("created_at", f"{dfd}T00:00:00").lte("created_at", f"{dtd}T23:59:59").order("created_at", desc=True).execute().data or []
    exps = supabase.table("expenses").select("amount_kzt, employee_id").gte("expense_date", str(dfd)).lte("expense_date", str(dtd)).execute().data or []
    pays = supabase.table("payroll").select("amount_kzt").gte("pay_date", str(dfd)).lte("pay_date", str(dtd)).execute().data or []

    trev, tcogs, two, rcash, rcard, rqr = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
    for m in mres:
        q, pr = float(m["quantity"]), float(m["price_kzt"] or 0)
        if m["movement_type"] == "sale":
            amt = q * pr
            trev += amt
            tcogs += q * float((m.get("batches") or {}).get("cost_price_kzt") or 0)
            _, pm, _ = parse_sale_meta(m.get("comment"))
            if pm == "Безналичные":
                rcard += amt
            elif pm == "QR":
                rqr += amt
            else:
                rcash += amt
        elif m["movement_type"] == "write_off":
            two += q * pr

    texp_gen = sum(float(e["amount_kzt"]) for e in exps if not e.get("employee_id"))
    tpay = sum(float(p["amount_kzt"]) for p in pays)
    net_profit = trev - tcogs - two - texp_gen - tpay
    rent = (net_profit / trev * 100) if trev > 0 else 0.0

    r1, r2, r3 = st.columns(3)
    r1.metric("💵 Выручка от продаж", f"{trev:,.2f} ₸")
    r2.metric("🥩 Себестоимость продаж", f"{tcogs:,.2f} ₸")
    r3.metric("🗑️ Списания / Брак", f"{two:,.2f} ₸")

    p1, p2, p3 = st.columns(3)
    p1.metric("💵 Касса: Наличные", f"{rcash:,.2f} ₸")
    p2.metric("💳 Касса: Безналичные", f"{rcard:,.2f} ₸")
    p3.metric("📱 Касса: QR", f"{rqr:,.2f} ₸")

    r4, r5, r6, r7 = st.columns(4)
    r4.metric("🏢 Общие доп. расходы", f"{texp_gen:,.2f} ₸")
    r5.metric("👷 Начислено зарплат", f"{tpay:,.2f} ₸")
    r6.metric("📈 Чистая прибыль", f"{net_profit:,.2f} ₸")
    r7.metric("📊 Рентабельность", f"{rent:.1f} %")

    if mres:
        st.dataframe(pd.DataFrame([{"Дата": m["created_at"][:16].replace("T", " "), "Тип": m["movement_type"], "Товар": (m.get("items") or {}).get("name", ""), "Кол-во": float(m["quantity"]), "Цена (₸)": float(m["price_kzt"] or 0), "Сумма (₸)": round(float(m["quantity"]) * float(m["price_kzt"] or 0), 2), "Комментарий": m.get("comment") or ""} for m in mres]), use_container_width=True, hide_index=True)

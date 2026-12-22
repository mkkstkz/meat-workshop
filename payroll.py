import streamlit as st
import pandas as pd
from datetime import datetime, timedelta, date

def render_payroll(supabase, user):
    st.subheader("💵 Заработная плата и расчёты с сотрудниками")
    emps = supabase.table("employees").select("*").order("full_name").execute().data or []

    t_hist, t_add, t_edit = st.tabs([
        "📋 Ведомость и журнал выплат",
        "➕ Начислить ЗП / Премию",
        "✏️ Изменить / Удалить запись"
    ])

    with t_hist:
        d1, d2 = st.columns(2)
        pf = d1.date_input("С даты:", value=datetime.now().date() - timedelta(days=30), key="pay_f")
        pt = d2.date_input("По дату:", value=datetime.now().date(), key="pay_t")

        pay_rows = supabase.table("payroll").select("*, employees(id, full_name, position)").gte("pay_date", str(pf)).lte("pay_date", str(pt)).order("pay_date", desc=True).execute().data or []
        emp_exps = supabase.table("expenses").select("*, employees(id, full_name, position)").not_.is_("employee_id", "null").gte("expense_date", str(pf)).lte("expense_date", str(pt)).execute().data or []

        if not pay_rows and not emp_exps:
            st.info("За выбранный период начислений и персональных расходов по сотрудникам нет.")
        else:
            tot_accrued = sum(float(x["amount_kzt"]) for x in pay_rows)
            tot_deduct = sum(float(x["amount_kzt"]) for x in emp_exps)
            tot_net = tot_accrued - tot_deduct

            m1, m2, m3 = st.columns(3)
            m1.metric("💰 Начислено (ЗП / премии)", f"{tot_accrued:,.2f} ₸")
            m2.metric("📉 Удержано / Расходы на сотр.", f"{tot_deduct:,.2f} ₸")
            m3.metric("💵 Итого к выплате на руки", f"{tot_net:,.2f} ₸")

            # Сводная ведомость по каждому сотруднику
            summary = {}
            for e in emps:
                summary[e["id"]] = {
                    "Сотрудник": e["full_name"],
                    "Должность": e["position"],
                    "Начислено (₸)": 0.0,
                    "Расходы / Авансы (₸)": 0.0
                }

            for x in pay_rows:
                eid = x.get("employee_id")
                if eid:
                    if eid not in summary:
                        ei = x.get("employees") or {}
                        summary[eid] = {"Сотрудник": ei.get("full_name", "—"), "Должность": ei.get("position", "—"), "Начислено (₸)": 0.0, "Расходы / Авансы (₸)": 0.0}
                    summary[eid]["Начислено (₸)"] += float(x["amount_kzt"])

            for x in emp_exps:
                eid = x.get("employee_id")
                if eid:
                    if eid not in summary:
                        ei = x.get("employees") or {}
                        summary[eid] = {"Сотрудник": ei.get("full_name", "—"), "Должность": ei.get("position", "—"), "Начислено (₸)": 0.0, "Расходы / Авансы (₸)": 0.0}
                    summary[eid]["Расходы / Авансы (₸)"] += float(x["amount_kzt"])

            ved_rows = []
            for v in summary.values():
                if v["Начислено (₸)"] > 0 or v["Расходы / Авансы (₸)"] > 0:
                    ved_rows.append({
                        "Сотрудник": v["Сотрудник"],
                        "Должность": v["Должность"],
                        "Начислено (₸)": round(v["Начислено (₸)"], 2),
                        "Расходы / Удержания (₸)": round(v["Расходы / Авансы (₸)"], 2),
                        "К выплате на руки (₸)": round(v["Начислено (₸)"] - v["Расходы / Авансы (₸)"], 2)
                    })

            if ved_rows:
                st.markdown("#### Сводная расчётная ведомость за период")
                st.dataframe(pd.DataFrame(ved_rows), use_container_width=True, hide_index=True)

            if pay_rows:
                st.markdown("#### Журнал начислений заработной платы")
                st.dataframe(pd.DataFrame([{
                    "Дата": x["pay_date"],
                    "Сотрудник": (x.get("employees") or {}).get("full_name", "—"),
                    "Должность": (x.get("employees") or {}).get("position", "—"),
                    "Вид начисления": x["pay_type"],
                    "Сумма (₸)": float(x["amount_kzt"]),
                    "Комментарий": x.get("comment") or "—",
                    "Кто записал": x.get("created_by") or "—"
                } for x in pay_rows]), use_container_width=True, hide_index=True)

    with t_add:
        active_emps = [e for e in emps if e.get("is_active", True)]
        if not active_emps:
            st.warning("Сначала добавьте сотрудников во вкладке **«⚙️ Справочники -> 🧑‍🔧 Сотрудники цеха»**.")
        else:
            st.caption("💡 Авансы, выданная спецодежда или личные расходы сотрудника из вкладки **«💸 Доп. расходы»** автоматически вычитаются при расчёте суммы к выплате.")
            with st.form("pay_add_form", clear_on_submit=True):
                p_date = st.date_input("Дата начисления", value=datetime.now().date())
                emp_map = {f"{e['full_name']} ({e['position']})": e["id"] for e in active_emps}
                sel_e = st.selectbox("Сотрудник *", list(emp_map.keys()))
                p_type = st.selectbox("Вид начисления *", ["Заработная плата (оклад)", "Сдельная оплата (выработка)", "Премия", "Отпускные / Больничный"])
                p_sum = st.number_input("Сумма начисления (₸) *", min_value=100.0, step=1000.0, format="%.2f")
                p_comm = st.text_input("Комментарий", placeholder="Например: Оклад за декабрь")

                if st.form_submit_button("💾 Сохранить начисление", type="primary"):
                    supabase.table("payroll").insert({
                        "pay_date": str(p_date),
                        "employee_id": emp_map[sel_e],
                        "pay_type": p_type,
                        "amount_kzt": p_sum,
                        "comment": p_comm.strip(),
                        "created_by": user["full_name"]
                    }).execute()
                    st.success(f"Начисление {p_sum:,.2f} ₸ для сотрудника «{sel_e}» сохранено!")
                    st.rerun()

    with t_edit:
        rec_pay = supabase.table("payroll").select("*, employees(full_name)").order("pay_date", desc=True).limit(100).execute().data or []
        if not rec_pay:
            st.info("Пока нет записей для изменения.")
        else:
            pmap = {f"{x['pay_date']} | {(x.get('employees') or {}).get('full_name', '—')} | {x['pay_type']} | {float(x['amount_kzt']):,.2f} ₸": x for x in rec_pay}
            po = pmap[st.selectbox("Выберите запись", list(pmap.keys()))]

            with st.form("pay_edit_form"):
                cur_d = date.fromisoformat(po["pay_date"]) if po.get("pay_date") else datetime.now().date()
                nd = st.date_input("Дата", value=cur_d)
                all_e = {f"{e['full_name']} ({e['position']})": e["id"] for e in emps}
                e_keys = list(all_e.keys())
                e_idx = 0
                for idx_i, eid in enumerate(all_e.values()):
                    if eid == po.get("employee_id"):
                        e_idx = idx_i
                        break
                ne = st.selectbox("Сотрудник", e_keys, index=e_idx) if e_keys else None
                ptypes = ["Заработная плата (оклад)", "Сдельная оплата (выработка)", "Премия", "Отпускные / Больничный"]
                nt = st.selectbox("Вид начисления", ptypes, index=ptypes.index(po["pay_type"]) if po["pay_type"] in ptypes else 0)
                ns = st.number_input("Сумма (₸)", min_value=1.0, value=float(po["amount_kzt"]), step=1000.0, format="%.2f")
                nc = st.text_input("Комментарий", value=po.get("comment") or "")

                b1, b2 = st.columns(2)
                if b1.form_submit_button("💾 Сохранить изменения", type="primary", use_container_width=True):
                    supabase.table("payroll").update({
                        "pay_date": str(nd),
                        "employee_id": all_e[ne] if ne else po.get("employee_id"),
                        "pay_type": nt,
                        "amount_kzt": ns,
                        "comment": nc.strip()
                    }).eq("id", po["id"]).execute()
                    st.success("Запись обновлена!")
                    st.rerun()
                if b2.form_submit_button("🗑️ Удалить запись", use_container_width=True):
                    supabase.table("payroll").delete().eq("id", po["id"]).execute()
                    st.rerun()

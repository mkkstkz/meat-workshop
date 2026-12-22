import streamlit as st
import pandas as pd
from datetime import datetime, timedelta, date

def render_payroll(supabase, user):
    st.subheader("💵 Заработная плата сотрудников цеха")
    emps = supabase.table("employees").select("*").order("full_name").execute().data or []

    t_hist, t_add, t_edit = st.tabs([
        "📋 Журнал зарплат и сводка",
        "➕ Начислить / Выдать ЗП",
        "✏️ Изменить / Удалить запись"
    ])

    with t_hist:
        d1, d2 = st.columns(2)
        pf = d1.date_input("С даты:", value=datetime.now().date() - timedelta(days=30), key="pay_f")
        pt = d2.date_input("По дату:", value=datetime.now().date(), key="pay_t")
        rows = supabase.table("payroll").select("*, employees(full_name, position)").gte("pay_date", str(pf)).lte("pay_date", str(pt)).order("pay_date", desc=True).execute().data or []

        if not rows:
            st.info("За выбранный период записей по заработной плате нет.")
        else:
            tot_pay = sum(float(x["amount_kzt"]) for x in rows)
            st.metric("💰 Итого начислено / выдано за период", f"{tot_pay:,.2f} ₸")

            summary = {}
            for x in rows:
                ei = x.get("employees") or {}
                fn = f"{ei.get('full_name', 'Сотрудник не указан')} ({ei.get('position', '—')})"
                summary[fn] = summary.get(fn, 0.0) + float(x["amount_kzt"])

            st.markdown("#### Итого по каждому сотруднику за период")
            st.dataframe(pd.DataFrame([{"Сотрудник": k, "Сумма (₸)": round(v, 2)} for k, v in summary.items()]), use_container_width=True, hide_index=True)

            st.markdown("#### Детальный журнал выплат и начислений")
            st.dataframe(pd.DataFrame([{
                "Дата": x["pay_date"],
                "Сотрудник": (x.get("employees") or {}).get("full_name", "—"),
                "Должность": (x.get("employees") or {}).get("position", "—"),
                "Вид выплаты": x["pay_type"],
                "Сумма (₸)": float(x["amount_kzt"]),
                "Комментарий": x.get("comment") or "—",
                "Кто записал": x.get("created_by") or "—"
            } for x in rows]), use_container_width=True, hide_index=True)

    with t_add:
        active_emps = [e for e in emps if e.get("is_active", True)]
        if not active_emps:
            st.warning("Сначала добавьте сотрудников во вкладке **«⚙️ Справочники -> 🧑‍🔧 Сотрудники цеха»**.")
        else:
            with st.form("pay_add_form", clear_on_submit=True):
                p_date = st.date_input("Дата выплаты / начисления", value=datetime.now().date())
                emp_map = {f"{e['full_name']} ({e['position']})": e["id"] for e in active_emps}
                sel_e = st.selectbox("Сотрудник *", list(emp_map.keys()))
                p_type = st.selectbox("Вид выплаты *", ["Заработная плата (оклад)", "Аванс", "Сдельная оплата (выработка)", "Премия", "Отпускные / Больничный"])
                p_sum = st.number_input("Сумма (₸) *", min_value=100.0, step=1000.0, format="%.2f")
                p_comm = st.text_input("Комментарий", placeholder="Например: ЗП за первую половину месяца")

                if st.form_submit_button("💾 Сохранить выплату", type="primary"):
                    supabase.table("payroll").insert({
                        "pay_date": str(p_date),
                        "employee_id": emp_map[sel_e],
                        "pay_type": p_type,
                        "amount_kzt": p_sum,
                        "comment": p_comm.strip(),
                        "created_by": user["full_name"]
                    }).execute()
                    st.success(f"Выплата {p_sum:,.2f} ₸ для сотрудника «{sel_e}» сохранена!")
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
                ptypes = ["Заработная плата (оклад)", "Аванс", "Сдельная оплата (выработка)", "Премия", "Отпускные / Больничный"]
                nt = st.selectbox("Вид выплаты", ptypes, index=ptypes.index(po["pay_type"]) if po["pay_type"] in ptypes else 0)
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

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta

def parse_sale_meta(comm_str):
    author, pay_method, text = "—", "Наличные", comm_str or ""
    if text.startswith("[") and "]" in text:
        author = text[1:text.index("]")]
        text = text[text.index("]") + 1:].strip()
    if text.startswith("{") and "}" in text:
        pay_method = text[1:text.index("}")]
        text = text[text.index("}") + 1:].strip()
    return author, pay_method, text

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
                pay_opt = st.radio("Способ оплаты *", ["💵 Наличные", "💳 Безналичные", "📱 QR"], horizontal=True)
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
                        clean_pm = pay_opt.split(" ", 1)[1] if " " in pay_opt else pay_opt
                        full_comm = f"[{user['full_name']}] {{{clean_pm}}} {scm.strip()}"
                        supabase.table("batches").update({"current_quantity": round(cq - sq, 3)}).eq("id", bo["id"]).execute()
                        supabase.table("movements").insert({"movement_type": "sale", "item_id": bo["item_id"], "batch_id": bo["id"], "counterparty_id": cmap[sc], "quantity": sq, "price_kzt": sp, "comment": full_comm}).execute()
                        st.success(f"Отгружено на {sq * sp:,.2f} ₸ ({pay_opt})!")

    with t_hist:
        cd1, cd2 = st.columns(2)
        s_from = cd1.date_input("С даты:", value=datetime.now().date() - timedelta(days=30), key="sh_from")
        s_to = cd2.date_input("По дату:", value=datetime.now().date(), key="sh_to")
        sales_data = supabase.table("movements").select("*, items(name, unit), batches(batch_number, cost_price_kzt), counterparties(name)").eq("movement_type", "sale").gte("created_at", f"{s_from}T00:00:00").lte("created_at", f"{s_to}T23:59:59").order("created_at", desc=True).execute().data or []
        if not sales_data:
            st.info("За выбранный период отгрузок не было.")
        else:
            tot_cash, tot_card, tot_qr, s_rows = 0.0, 0.0, 0.0, []
            for x in sales_data:
                author, pm, clean_c = parse_sale_meta(x.get("comment"))
                q, pr = float(x["quantity"]), float(x["price_kzt"] or 0)
                amt = round(q * pr, 2)
                if pm == "Безналичные":
                    tot_card += amt
                elif pm == "QR":
                    tot_qr += amt
                else:
                    tot_cash += amt
                b_info = x.get("batches") or {}
                row = {"Дата": x["created_at"][:16].replace("T", " "), "Покупатель": (x.get("counterparties") or {}).get("name") or "Розница", "Товар": (x.get("items") or {}).get("name", ""), "Партия": b_info.get("batch_number", "—"), "Кол-во": q, "Цена (₸)": pr, "Сумма (₸)": amt, "Способ оплаты": pm, "Комментарий": clean_c or "—", "Кто отгрузил": author}
                if fin_ok:
                    row["Прибыль (₸)"] = round(amt - (q * float(b_info.get("cost_price_kzt") or 0)), 2)
                s_rows.append(row)
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("💰 Итого за период", f"{(tot_cash + tot_card + tot_qr):,.2f} ₸")
            m2.metric("💵 Наличные", f"{tot_cash:,.2f} ₸")
            m3.metric("💳 Безналичные", f"{tot_card:,.2f} ₸")
            m4.metric("📱 QR", f"{tot_qr:,.2f} ₸")
            st.dataframe(pd.DataFrame(s_rows), use_container_width=True, hide_index=True)

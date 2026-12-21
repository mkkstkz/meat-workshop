import streamlit as st
import pandas as pd
from datetime import datetime, timedelta

def render_sales(supabase, batches, cps, user):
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
            scm = st.text_input("Комментарий")
            if st.form_submit_button("💰 Провести отгрузку", type="primary"):
                bo = fbmap[sfb]
                cq = float(bo["current_quantity"])
                if sq > cq + 0.0001:
                    st.error("Больше остатка!")
                else:
                    supabase.table("batches").update({"current_quantity": round(cq - sq, 3)}).eq("id", bo["id"]).execute()
                    supabase.table("movements").insert({
                        "movement_type": "sale", "item_id": bo["item_id"], "batch_id": bo["id"],
                        "counterparty_id": cmap[sc], "quantity": sq, "price_kzt": sp,
                        "comment": f"[{user['full_name']}] {scm}"
                    }).execute()
                    st.success(f"Отгружено на {sq * sp:,.2f} ₸!")

def render_reports(supabase, batches):
    rv = sum(float(b["current_quantity"]) * float(b["cost_price_kzt"]) for b in batches if (b.get("items") or {}).get("type") == "raw")
    fv = sum(float(b["current_quantity"]) * float(b["cost_price_kzt"]) for b in batches if (b.get("items") or {}).get("type") == "finished")
    m1, m2 = st.columns(2)
    m1.metric("💰 Сырьё на складе", f"{rv:,.2f} ₸")
    m2.metric("🌭 Готовая продукция на складе", f"{fv:,.2f} ₸")
    st.divider()
    cd1, cd2 = st.columns(2)
    dfd = cd1.date_input("С:", value=datetime.now().date() - timedelta(days=30))
    dtd = cd2.date_input("По:", value=datetime.now().date())
    mres = supabase.table("movements").select("*, items(name, unit), batches(cost_price_kzt)").gte("created_at", f"{dfd}T00:00:00").lte("created_at", f"{dtd}T23:59:59").order("created_at", desc=True).execute().data or []

    trev = sum(float(m["quantity"]) * float(m["price_kzt"] or 0) for m in mres if m["movement_type"] == "sale")
    tcogs = sum(float(m["quantity"]) * float((m.get("batches") or {}).get("cost_price_kzt") or 0) for m in mres if m["movement_type"] == "sale")
    two = sum(float(m["quantity"]) * float(m["price_kzt"] or 0) for m in mres if m["movement_type"] == "write_off")
    profit = trev - tcogs - two
    rent = (profit / trev * 100) if trev > 0 else 0.0

    r1, r2, r3, r4 = st.columns(4)
    r1.metric("💵 Выручка", f"{trev:,.2f} ₸")
    r2.metric("🗑️ Списания / Потери", f"{two:,.2f} ₸")
    r3.metric("📈 Прибыль", f"{profit:,.2f} ₸")
    r4.metric("📊 Рентабельность", f"{rent:.1f} %")

    if mres:
        t_names = {"purchase": "➕ Приход", "production_in": "🏭 Выпуск", "production_out": "🥩 В пр-во", "sale": "💰 Продажа", "write_off": "🗑️ Списание", "return": "↩️ Возврат"}
        st.dataframe(pd.DataFrame([{
            "Дата": m["created_at"][:16].replace("T", " "),
            "Операция": t_names.get(m["movement_type"], m["movement_type"]),
            "Товар": (m.get("items") or {}).get("name", ""),
            "Кол-во": float(m["quantity"]),
            "Цена (₸)": float(m["price_kzt"] or 0),
            "Сумма (₸)": round(float(m["quantity"]) * float(m["price_kzt"] or 0), 2),
            "Комментарий": m.get("comment") or ""
        } for m in mres]), use_container_width=True, hide_index=True)

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta

def render_purchases(supabase, items, cps, user):
    fin_ok = user.get("role") in ("admin", "accountant")
    p_add, p_hist = st.tabs(["➕ Оформить приход сырья", "📋 Журнал прихода сырья"])

    with p_add:
        st.caption("💡 Если нужного мяса, специй или поставщика нет в списке — добавьте их во вкладке **«⚙️ Справочники»**.")
        raw_i = [i for i in items if i["type"] == "raw"]
        sups = [c for c in cps if c["type"] == "supplier"]

        if not raw_i:
            st.warning("В справочнике пока нет сырья. Перейдите во вкладку «⚙️ Справочники» и нажмите «➕ Добавить в справочник».")
        else:
            with st.form("p_f", clear_on_submit=True):
                smap = {"-- Без поставщика --": None}
                for s in sups:
                    smap[s["name"]] = s["id"]
                ss = st.selectbox("Поставщик (из справочника)", list(smap.keys()))
                imap = {f"{i['name']} [{i['category']}] ({i['unit']})": i for i in raw_i}
                si = st.selectbox("Сырьё (из справочника) *", list(imap.keys()))

                c1, c2, c3 = st.columns(3)
                pd_d = c1.date_input("Дата прихода", value=datetime.now().date())
                pq = c2.number_input("Количество *", min_value=0.001, step=1.0, format="%.3f")
                pp = c3.number_input("Цена за 1 ед. (₸) *", min_value=0.0, step=100.0, format="%.2f")
                pb = st.text_input("Номер партии / накладной (пусто = авто по дате)")

                if st.form_submit_button("💾 Оприходовать на склад", type="primary"):
                    io = imap[si]
                    exp = pd_d + timedelta(days=int(io.get("shelf_life_days") or 7))
                    ab = pb.strip() if pb.strip() else f"ПР-{pd_d.strftime('%d.%m.%Y')}"
                    rb = supabase.table("batches").insert({
                        "item_id": io["id"], "batch_number": ab, "initial_quantity": pq,
                        "current_quantity": pq, "cost_price_kzt": pp,
                        "production_date": str(pd_d), "expiry_date": str(exp)
                    }).execute()
                    if rb.data:
                        supabase.table("movements").insert({
                            "movement_type": "purchase", "item_id": io["id"],
                            "batch_id": rb.data[0]["id"], "counterparty_id": smap[ss],
                            "quantity": pq, "price_kzt": pp, "comment": f"[{user['full_name']}] Приход {ab}"
                        }).execute()
                        st.success(f"Приход {io['name']} ({pq} {io['unit']}) сохранён!")

    with p_hist:
        st.subheader("Полный журнал прихода сырья")
        cd1, cd2 = st.columns(2)
        pr_from = cd1.date_input("С даты:", value=datetime.now().date() - timedelta(days=30), key="pr_from")
        pr_to = cd2.date_input("По дату:", value=datetime.now().date(), key="pr_to")

        purch_data = supabase.table("movements").select(
            "*, items(name, unit, category), batches(batch_number, production_date, expiry_date), counterparties(name)"
        ).eq("movement_type", "purchase").gte("created_at", f"{pr_from}T00:00:00").lte("created_at", f"{pr_to}T23:59:59").order("created_at", desc=True).execute().data or []

        if not purch_data:
            st.info("За выбранный период приходов сырья не было.")
        else:
            tot_pq = sum(float(x["quantity"]) for x in purch_data)
            tot_psum = sum(float(x["quantity"]) * float(x["price_kzt"] or 0) for x in purch_data)
            m1, m2 = st.columns(2)
            m1.metric("🥩 Всего принято сырья", f"{tot_pq:,.3f} кг/шт/м")
            if fin_ok:
                m2.metric("💰 Общая сумма закупок", f"{tot_psum:,.2f} ₸")

            pr_rows = []
            for x in purch_data:
                comm = x.get("comment") or ""
                author = comm.split("]")[0].replace("[", "") if comm.startswith("[") and "]" in comm else "—"
                i_info = x.get("items") or {}
                b_info = x.get("batches") or {}
                cp_info = x.get("counterparties") or {}
                q = float(x["quantity"])
                pr = float(x["price_kzt"] or 0)

                row = {
                    "Дата прихода": b_info.get("production_date") or x["created_at"][:10],
                    "Время записи": x["created_at"][11:16],
                    "Поставщик": cp_info.get("name") or "Без поставщика",
                    "Сырьё": i_info.get("name", ""),
                    "Категория": i_info.get("category", ""),
                    "Партия": b_info.get("batch_number", "—"),
                    "Количество": f"{q:.3f} {i_info.get('unit', '')}",
                    "Годен до": b_info.get("expiry_date", "—"),
                    "Кто принял": author
                }
                if fin_ok:
                    row["Цена закупки (₸)"] = pr
                    row["Сумма (₸)"] = round(q * pr, 2)
                pr_rows.append(row)

            st.dataframe(pd.DataFrame(pr_rows), use_container_width=True, hide_index=True)

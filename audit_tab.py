import streamlit as st
import pandas as pd
import io
import json
import zipfile
from datetime import datetime, timedelta

def log_action(supabase, user, section, action_text):
    try:
        supabase.table("audit_logs").insert({
            "user_name": user.get("full_name", "—"),
            "username": user.get("username", "—"),
            "section": section,
            "action_text": action_text
        }).execute()
    except Exception:
        pass

def build_backup_zip(supabase):
    tables = [
        "items", "counterparties", "recipes", "recipe_ingredients",
        "batches", "movements", "expenses", "expense_categories",
        "employees", "payroll", "app_users", "app_roles", "audit_logs"
    ]
    buf = io.BytesIO()
    full_dump = {}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for t in tables:
            try:
                data = supabase.table(t).select("*").execute().data or []
            except Exception:
                data = []
            full_dump[t] = data
            df = pd.DataFrame(data)
            csv_bytes = df.to_csv(index=False).encode("utf-8-sig")
            zf.writestr(f"{t}.csv", csv_bytes)
        zf.writestr("full_database_backup.json", json.dumps(full_dump, ensure_ascii=False, indent=2, default=str))
    buf.seek(0)
    return buf.getvalue()

def render_audit(supabase):
    st.subheader("🕵️ Журнал действий сотрудников и Резервное копирование")

    st.info("💾 Вы можете в любой момент сохранить полную копию всех таблиц, остатков и журналов на компьютер в виде ZIP-архива (внутри файлы для Excel `.csv` и полная копия `.json`).")
    if st.button("📦 Подготовить резервную копию базы данных"):
        with st.spinner("Собираем все таблицы из облака..."):
            zip_data = build_backup_zip(supabase)
            fname = f"Muzhskaya_Kuhnya_Backup_{datetime.now().strftime('%Y-%m-%d_%H-%M')}.zip"
            st.download_button(
                label=f"📥 Скачать архив на ПК ({fname})",
                data=zip_data,
                file_name=fname,
                mime="application/zip",
                type="primary"
            )

    st.divider()
    st.markdown("#### История действий сотрудников")
    c1, c2, c3 = st.columns([1, 1, 1.2])
    d_from = c1.date_input("С даты:", value=datetime.now().date() - timedelta(days=7), key="aud_f")
    d_to = c2.date_input("По дату:", value=datetime.now().date(), key="aud_t")

    logs = supabase.table("audit_logs").select("*").gte("created_at", f"{d_from}T00:00:00").lte("created_at", f"{d_to}T23:59:59").order("created_at", desc=True).limit(500).execute().data or []

    users_in_logs = sorted(list({f"{x['user_name']} ({x['username']})" for x in logs}))
    sel_u = c3.selectbox("Фильтр по сотруднику:", ["Все сотрудники"] + users_in_logs)

    if not logs:
        st.info("За выбранный период действий не зафиксировано.")
    else:
        rows = []
        for x in logs:
            u_lbl = f"{x['user_name']} ({x['username']})"
            if sel_u != "Все сотрудники" and u_lbl != sel_u:
                continue
            dt_utc = datetime.fromisoformat(x["created_at"].replace("Z", "+00:00"))
            dt_kz = dt_utc + timedelta(hours=5)
            rows.append({
                "Дата": dt_kz.strftime("%d.%m.%Y"),
                "Время": dt_kz.strftime("%H:%M:%S"),
                "Сотрудник": x["user_name"],
                "Логин": x["username"],
                "Раздел": x["section"],
                "Действие": x["action_text"]
            })

        st.metric("📋 Всего записей за период", len(rows))
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

import streamlit as st
import pandas as pd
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

def render_audit(supabase):
    st.subheader("🕵️ Журнал действий сотрудников (Аудит)")
    st.caption("Здесь фиксируются все входы в систему, складские операции, финансовые записи и изменения в справочниках.")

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
            # Переводим время сервера (UTC) в время Казахстана (UTC+5)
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

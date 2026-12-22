import streamlit as st
import pandas as pd
import io
import json
import zipfile
from datetime import datetime, timedelta

TABLES_ORDER = [
    "app_roles", "app_users", "items", "counterparties",
    "recipes", "recipe_ingredients", "batches", "movements",
    "expense_categories", "employees", "expenses", "payroll", "audit_logs"
]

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
    buf = io.BytesIO()
    full_dump = {}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for t in TABLES_ORDER:
            try:
                data = supabase.table(t).select("*").execute().data or []
            except Exception:
                data = []
            full_dump[t] = data
            df = pd.DataFrame(data)
            zf.writestr(f"{t}.csv", df.to_csv(index=False).encode("utf-8-sig"))
        zf.writestr("full_database_backup.json", json.dumps(full_dump, ensure_ascii=False, indent=2, default=str))
    buf.seek(0)
    return buf.getvalue()

def restore_from_backup(supabase, uploaded_file):
    raw_bytes = uploaded_file.read()
    if uploaded_file.name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
            if "full_database_backup.json" not in zf.namelist():
                raise ValueError("Внутри архива не найден файл full_database_backup.json!")
            dump_data = json.loads(zf.read("full_database_backup.json").decode("utf-8"))
    else:
        dump_data = json.loads(raw_bytes.decode("utf-8"))

    restored_count = 0
    for t in TABLES_ORDER:
        rows = dump_data.get(t) or []
        if not rows:
            continue
        pk = "code" if t == "app_roles" else "id"
        # Загружаем пакетами по 200 записей
        for i in range(0, len(rows), 200):
            chunk = rows[i:i+200]
            supabase.table(t).upsert(chunk, on_conflict=pk).execute()
            restored_count += len(chunk)
    return restored_count

def render_audit(supabase):
    st.subheader("🕵️ Журнал действий и Резервное копирование")
    cur_user = st.session_state.get("user") or {"full_name": "Admin", "username": "admin"}

    c_b1, c_b2 = st.columns(2)
    with c_b1:
        st.markdown("#### 📥 Сохранить копию на ПК")
        st.caption("Скачает ZIP-архив со всеми таблицами для Excel (`.csv`) и файлом полного восстановления (`.json`).")
        zip_data = build_backup_zip(supabase)
        fname = f"Muzhskaya_Kuhnya_Backup_{(datetime.utcnow() + timedelta(hours=5)).strftime('%Y-%m-%d_%H-%M')}.zip"
        st.download_button(
            label="📥 Скачать резервную копию (.zip)",
            data=zip_data,
            file_name=fname,
            mime="application/zip",
            use_container_width=True
        )

    with c_b2:
        st.markdown("#### 📤 Восстановить базу из файла")
        st.caption("Выберите ранее скачанный файл `Muzhskaya_Kuhnya_....zip` или `full_database_backup.json`.")
        up_file = st.file_uploader("Файл резервной копии", type=["zip", "json"], label_visibility="collapsed")
        if up_file is not None:
            if st.button("🚀 Восстановить данные из этого файла", type="primary", use_container_width=True):
                try:
                    with st.spinner("Восстанавливаем таблицы в базу данных..."):
                        cnt = restore_from_backup(supabase, up_file)
                        log_action(supabase, cur_user, "Резервная копия", f"Выполнено восстановление из файла {up_file.name} (записей: {cnt})")
                    st.success(f"Готово! Успешно восстановлено записей: {cnt}.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Ошибка при чтении файла: {e}")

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

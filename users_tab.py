import streamlit as st
import pandas as pd

def render_users(supabase, roles_dict):
    st.subheader("👥 Логины и пароли для входа в программу")
    users = supabase.table("app_users").select("*").order("created_at").execute().data or []

    t_list, t_add, t_del = st.tabs([
        "📋 Список логинов (пароли и роли)",
        "➕ Добавить / Изменить пароль",
        "🗑️ Удалить логин"
    ])

    with t_list:
        if not users:
            st.info("Список пользователей пуст.")
        else:
            st.dataframe(pd.DataFrame([{
                "Сотрудник": u["full_name"],
                "Логин": u["username"],
                "Пароль": u["password"],
                "Роль": roles_dict.get(u["role"], u["role"])
            } for u in users]), use_container_width=True, hide_index=True)

    with t_add:
        st.caption("💡 Чтобы поменять пароль существующему сотруднику — введите его логин и новый пароль.")
        with st.form("form_users", clear_on_submit=True):
            fn = st.text_input("Имя / ФИО *", placeholder="Например: Айгуль (Бухгалтер)")
            un = st.text_input("Логин (латиницей) *", placeholder="buh")
            pw = st.text_input("Новый пароль *", placeholder="Введите пароль")
            rl = st.selectbox("Роль в программе *", ["accountant", "technologist", "manager", "admin"], format_func=lambda x: roles_dict[x])
            if st.form_submit_button("💾 Сохранить логин и пароль", type="primary"):
                if fn.strip() and un.strip() and pw.strip():
                    supabase.table("app_users").upsert({
                        "username": un.strip(),
                        "password": pw.strip(),
                        "full_name": fn.strip(),
                        "role": rl
                    }, on_conflict="username").execute()
                    st.success(f"Пользователь «{un.strip()}» сохранён!")
                    st.rerun()
                else:
                    st.error("Заполните все поля!")

    with t_del:
        del_candidates = [u for u in users if u["username"] != "admin"]
        if not del_candidates:
            st.info("Нет дополнительных логинов для удаления (главный логин admin защищён).")
        else:
            umap = {f"{u['full_name']} (логин: {u['username']})": u["id"] for u in del_candidates}
            sel_u = st.selectbox("Выберите логин для удаления", list(umap.keys()))
            if st.button("🗑️ Удалить выбранный логин", type="primary"):
                supabase.table("app_users").delete().eq("id", umap[sel_u]).execute()
                st.success("Логин удалён!")
                st.rerun()

import streamlit as st
import pandas as pd
import uuid
from audit_tab import log_action

PERM_LABELS = {
    "stock": "📦 Склад (остатки и списание)",
    "purchases": "➕ Приход сырья",
    "production": "🏭 Производство и рецепты",
    "sales": "🚚 Реализация и отгрузки",
    "payroll": "💵 Заработная плата",
    "expenses": "💸 Доп. расходы",
    "reports": "📊 Финансовые отчёты",
    "catalog": "⚙️ Справочники",
    "users": "👥 Управление пользователями",
    "audit": "🕵️ Журнал действий (Аудит)",
    "finance": "💰 Видеть цены, себестоимость и прибыль (₸)"
}

def render_users(supabase, current_user):
    st.subheader("👥 Сотрудники, роли и настройка прав доступа")
    users = supabase.table("app_users").select("*").order("created_at").execute().data or []
    roles = supabase.table("app_roles").select("*").order("name").execute().data or []
    role_map = {r["code"]: r for r in roles}

    t_list, t_add, t_roles, t_del = st.tabs([
        "📋 Список доступов",
        "➕ Назначить логин и роль",
        "🛡️ Конструктор ролей (добавить / изменить права)",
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
                "Роль": role_map.get(u["role"], {}).get("name", u["role"])
            } for u in users]), use_container_width=True, hide_index=True)

    with t_add:
        if not roles:
            st.warning("Сначала создайте хотя бы одну роль во вкладке «🛡️ Конструктор ролей».")
        else:
            emps = supabase.table("employees").select("full_name, position").eq("is_active", True).order("full_name").execute().data or []
            st.caption("💡 Вы можете выбрать сотрудника из справочника или вписать имя вручную. Чтобы сменить роль или пароль — укажите существующий логин.")

            sel_emp = st.selectbox("Быстрый выбор из штата цеха (необязательно)", ["-- Ввести имя вручную --"] + [f"{e['full_name']} ({e['position']})" for e in emps])
            def_name = sel_emp.split(" (")[0] if sel_emp != "-- Ввести имя вручную --" else ""

            with st.form("form_users", clear_on_submit=True):
                fn = st.text_input("Имя / ФИО сотрудника *", value=def_name)
                un = st.text_input("Логин для входа (латиницей) *", placeholder="например: sklad1")
                pw = st.text_input("Пароль *", placeholder="Введите пароль")
                r_opts = {r["name"]: r["code"] for r in roles}
                sel_r = st.selectbox("Присвоить роль *", list(r_opts.keys()))

                if st.form_submit_button("💾 Сохранить доступ сотрудника", type="primary"):
                    if fn.strip() and un.strip() and pw.strip():
                        supabase.table("app_users").upsert({
                            "username": un.strip(),
                            "password": pw.strip(),
                            "full_name": fn.strip(),
                            "role": r_opts[sel_r]
                        }, on_conflict="username").execute()
                        log_action(supabase, current_user, "Пользователи", f"Сохранён доступ для {fn.strip()} (логин: {un.strip()}, роль: {sel_r})")
                        st.success(f"Сотруднику «{fn.strip()}» назначена роль «{sel_r}»!")
                        st.rerun()
                    else:
                        st.error("Заполните ФИО, логин и пароль!")

    with t_roles:
        c_new, c_edit = st.columns(2)
        with c_new:
            st.markdown("#### ➕ Создать новую роль")
            with st.form("new_role_form", clear_on_submit=True):
                r_name = st.text_input("Название новой роли *", placeholder="Например: Кладовщик или Старший смены")
                st.markdown("**Отметьте, что доступно этой роли:**")
                new_p = {}
                for k, lbl in PERM_LABELS.items():
                    new_p[k] = st.checkbox(lbl, value=(k == "stock"), key=f"nr_{k}")
                if st.form_submit_button("➕ Создать роль", type="primary", use_container_width=True):
                    if not r_name.strip():
                        st.error("Введите название роли!")
                    else:
                        code = f"role_{uuid.uuid4().hex[:6]}"
                        supabase.table("app_roles").insert({"code": code, "name": r_name.strip(), "perms": new_p}).execute()
                        log_action(supabase, current_user, "Роли", f"Создана новая роль «{r_name.strip()}»")
                        st.success(f"Роль «{r_name.strip()}» создана!")
                        st.rerun()

        with c_edit:
            st.markdown("#### ✏️ Изменить права существующей роли")
            if roles:
                er_map = {r["name"]: r for r in roles}
                sel_er = st.selectbox("Выберите роль", list(er_map.keys()))
                ro = er_map[sel_er]
                cur_p = ro.get("perms") or {}
                with st.form("edit_role_form"):
                    upd_name = st.text_input("Название роли", value=ro["name"])
                    upd_p = {}
                    for k, lbl in PERM_LABELS.items():
                        upd_p[k] = st.checkbox(lbl, value=bool(cur_p.get(k, False)), key=f"er_{ro['code']}_{k}")
                    b1, b2 = st.columns(2)
                    if b1.form_submit_button("💾 Сохранить права", type="primary", use_container_width=True):
                        supabase.table("app_roles").update({"name": upd_name.strip(), "perms": upd_p}).eq("code", ro["code"]).execute()
                        log_action(supabase, current_user, "Роли", f"Изменены права для роли «{upd_name.strip()}»")
                        st.success("Права обновлены!")
                        st.rerun()
                    if ro["code"] != "admin":
                        if b2.form_submit_button("🗑️ Удалить роль", use_container_width=True):
                            supabase.table("app_roles").delete().eq("code", ro["code"]).execute()
                            log_action(supabase, current_user, "Роли", f"Удалена роль «{ro['name']}»")
                            st.rerun()

    with t_del:
        del_candidates = [u for u in users if u["username"] != "admin"]
        if not del_candidates:
            st.info("Нет дополнительных логинов для удаления.")
        else:
            umap = {f"{u['full_name']} (логин: {u['username']})": u for u in del_candidates}
            sel_u = st.selectbox("Выберите логин", list(umap.keys()))
            if st.button("🗑️ Удалить логин", type="primary"):
                target_u = umap[sel_u]
                supabase.table("app_users").delete().eq("id", target_u["id"]).execute()
                log_action(supabase, current_user, "Пользователи", f"Удалён логин {target_u['username']} ({target_u['full_name']})")
                st.rerun()

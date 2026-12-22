import streamlit as st
import pandas as pd

def render_catalog(supabase, items, cps):
    st.subheader("⚙️ Справочники цеха")
    tab_add, tab_edit, tab_cp, tab_exp, tab_emp = st.tabs([
        "➕ Номенклатура",
        "✏️ Изменить позицию",
        "🤝 Поставщики / Клиенты",
        "💸 Статьи расходов",
        "🧑‍🔧 Сотрудники цеха"
    ])

    with tab_add:
        c1, c2 = st.columns([1, 1.4])
        with c1:
            st.markdown("#### Новая позиция")
            with st.form("form_new_item", clear_on_submit=True):
                name = st.text_input("Название *", placeholder="Например: Перец чёрный или Говядина")
                item_type = st.selectbox("Тип *", ["Сырьё", "Готовая продукция"])
                category = st.selectbox("Категория *", ["Мясо", "Сало и шпик", "Специи", "Оболочка", "Маринады и добавки", "Колбасы", "Полуфабрикаты", "Шашлык", "Прочее"])
                unit = st.selectbox("Ед. измерения *", ["кг", "шт", "л", "м"])
                shelf = st.number_input("Срок годности (дн.) *", min_value=1, value=14)
                if st.form_submit_button("➕ Добавить в справочник", type="primary", use_container_width=True):
                    if name.strip():
                        t_val = "raw" if item_type == "Сырьё" else "finished"
                        supabase.table("items").insert({"name": name.strip(), "type": t_val, "category": category, "unit": unit, "shelf_life_days": int(shelf)}).execute()
                        st.success("Добавлено!")
                        st.rerun()
        with c2:
            st.markdown("#### Текущий справочник")
            if items:
                st.dataframe(pd.DataFrame([{"Название": i["name"], "Тип": "Сырьё" if i["type"] == "raw" else "Готовая", "Категория": i["category"], "Ед.": i["unit"], "Срок": i["shelf_life_days"]} for i in items]), use_container_width=True, hide_index=True)

    with tab_edit:
        if items:
            edit_map = {f"{i['name']} ({'Сырьё' if i['type']=='raw' else 'Готовая'})": i for i in items}
            obj = edit_map[st.selectbox("Выберите позицию", list(edit_map.keys()))]
            with st.form("form_edit_item"):
                new_name = st.text_input("Название", value=obj["name"])
                cats = ["Мясо", "Сало и шпик", "Специи", "Оболочка", "Маринады и добавки", "Колбасы", "Полуфабрикаты", "Шашлык", "Прочее"]
                new_cat = st.selectbox("Категория", cats, index=cats.index(obj["category"]) if obj["category"] in cats else 0)
                units = ["кг", "шт", "л", "м"]
                new_unit = st.selectbox("Ед. измерения", units, index=units.index(obj["unit"]) if obj["unit"] in units else 0)
                new_shelf = st.number_input("Срок годности (дн.)", min_value=1, value=int(obj.get("shelf_life_days") or 7))
                b1, b2 = st.columns(2)
                if b1.form_submit_button("💾 Сохранить", type="primary", use_container_width=True):
                    supabase.table("items").update({"name": new_name.strip(), "category": new_cat, "unit": new_unit, "shelf_life_days": int(new_shelf)}).eq("id", obj["id"]).execute()
                    st.rerun()
                if b2.form_submit_button("🗑️ Удалить", use_container_width=True):
                    try:
                        supabase.table("items").delete().eq("id", obj["id"]).execute()
                        st.rerun()
                    except Exception:
                        st.error("Уже используется в операциях!")

    with tab_cp:
        c_l, c_r = st.columns([1, 1.4])
        with c_l:
            with st.form("form_new_cp", clear_on_submit=True):
                cp_name = st.text_input("Название *", placeholder="ТОО АгроМясо или Точка №1")
                cp_type = st.selectbox("Тип *", ["Поставщик сырья", "Покупатель (опт / розница)", "Своя торговая точка"])
                cp_phone = st.text_input("Телефон")
                if st.form_submit_button("➕ Добавить", type="primary", use_container_width=True):
                    if cp_name.strip():
                        tc = "supplier" if cp_type.startswith("Поставщик") else ("store" if cp_type.startswith("Своя") else "customer")
                        supabase.table("counterparties").insert({"name": cp_name.strip(), "type": tc, "phone": cp_phone.strip()}).execute()
                        st.rerun()
        with c_r:
            if cps:
                tr = {"supplier": "Поставщик", "customer": "Покупатель", "store": "Торговая точка"}
                st.dataframe(pd.DataFrame([{"Название": c["name"], "Тип": tr.get(c["type"], c["type"]), "Телефон": c.get("phone") or "—"} for c in cps]), use_container_width=True, hide_index=True)

    with tab_exp:
        exp_cats = supabase.table("expense_categories").select("*").order("name").execute().data or []
        el, er = st.columns([1, 1.4])
        with el:
            st.markdown("#### Добавить статью расходов")
            with st.form("form_exp_cat", clear_on_submit=True):
                ec_name = st.text_input("Название статьи *", placeholder="Например: Электроэнергия или Зарплата")
                if st.form_submit_button("➕ Добавить в справочник", type="primary", use_container_width=True):
                    if ec_name.strip():
                        try:
                            supabase.table("expense_categories").insert({"name": ec_name.strip()}).execute()
                            st.rerun()
                        except Exception:
                            st.warning("Такая статья уже есть!")

            if exp_cats:
                st.divider()
                ec_map = {x["name"]: x for x in exp_cats}
                sel_ec = st.selectbox("Изменить / Удалить статью", list(ec_map.keys()))
                with st.form("form_edit_ec"):
                    upd_ec_name = st.text_input("Новое название", value=sel_ec)
                    b_ed, b_dl = st.columns(2)
                    if b_ed.form_submit_button("💾 Изменить", use_container_width=True):
                        if upd_ec_name.strip():
                            supabase.table("expense_categories").update({"name": upd_ec_name.strip()}).eq("id", ec_map[sel_ec]["id"]).execute()
                            st.rerun()
                    if b_dl.form_submit_button("🗑️ Удалить", use_container_width=True):
                        supabase.table("expense_categories").delete().eq("id", ec_map[sel_ec]["id"]).execute()
                        st.rerun()

        with er:
            st.markdown("#### Сохранённые статьи расходов")
            if exp_cats:
                st.dataframe(pd.DataFrame([{"№": idx + 1, "Наименование статьи": x["name"]} for idx, x in enumerate(exp_cats)]), use_container_width=True, hide_index=True)

    with tab_emp:
        emps = supabase.table("employees").select("*").order("full_name").execute().data or []
        em_l, em_r = st.columns([1, 1.4])
        with em_l:
            st.markdown("#### Добавить сотрудника цеха")
            with st.form("form_add_emp", clear_on_submit=True):
                emp_name = st.text_input("ФИО сотрудника *", placeholder="Например: Серикбаев Азамат")
                emp_pos = st.text_input("Должность *", placeholder="Например: Обвальщик / Мясник / Водитель")
                emp_phone = st.text_input("Телефон", placeholder="+7 701 ...")
                if st.form_submit_button("➕ Добавить сотрудника", type="primary", use_container_width=True):
                    if emp_name.strip() and emp_pos.strip():
                        supabase.table("employees").insert({
                            "full_name": emp_name.strip(),
                            "position": emp_pos.strip(),
                            "phone": emp_phone.strip(),
                            "is_active": True
                        }).execute()
                        st.success("Сотрудник добавлен!")
                        st.rerun()
                    else:
                        st.error("Укажите ФИО и должность!")

            if emps:
                st.divider()
                st.markdown("#### Изменить статус / данные")
                emp_map = {f"{e['full_name']} ({e['position']})": e for e in emps}
                sel_emp = st.selectbox("Сотрудник", list(emp_map.keys()))
                eo = emp_map[sel_emp]
                with st.form("form_ed_emp"):
                    n_fn = st.text_input("ФИО", value=eo["full_name"])
                    n_ps = st.text_input("Должность", value=eo["position"])
                    n_ph = st.text_input("Телефон", value=eo.get("phone") or "")
                    n_ac = st.checkbox("Работает в штате", value=bool(eo.get("is_active", True)))
                    if st.form_submit_button("💾 Сохранить изменения", use_container_width=True):
                        supabase.table("employees").update({
                            "full_name": n_fn.strip(), "position": n_ps.strip(),
                            "phone": n_ph.strip(), "is_active": n_ac
                        }).eq("id", eo["id"]).execute()
                        st.rerun()

        with em_r:
            st.markdown("#### Список сотрудников цеха")
            if not emps:
                st.info("Список сотрудников пуст. Добавьте первого слева.")
            else:
                st.dataframe(pd.DataFrame([{
                    "ФИО": e["full_name"],
                    "Должность": e["position"],
                    "Телефон": e.get("phone") or "—",
                    "Статус": "✅ Работает" if e.get("is_active", True) else "⛔ Уволен"
                } for e in emps]), use_container_width=True, hide_index=True)

def render_users(supabase, roles_dict):
    st.subheader("👥 Логины для входа в программу")
    users = supabase.table("app_users").select("*").order("created_at").execute().data or []
    u1, u2 = st.columns([1, 1.4])
    with u1:
        with st.form("form_users", clear_on_submit=True):
            fn = st.text_input("Имя / ФИО *")
            un = st.text_input("Логин *")

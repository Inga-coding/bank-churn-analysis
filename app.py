import logging
import os
import sqlite3
import pandas as pd
import streamlit as st

log = logging.getLogger("ui")
if not log.handlers:
    handler = logging.FileHandler("app.log", encoding="utf-8")
    handler.setFormatter(
        logging.Formatter("%(asctime)s | %(name)s | %(levelname)s | %(message)s")
    )
    log.addHandler(handler)
    log.setLevel(logging.INFO)

st.set_page_config(page_title="Відтік клієнтів банку", layout="wide")
st.title("Аналіз відтоку клієнтів банку (Churn)")

DB_PATH = "churn.db"

if not os.path.exists(DB_PATH):
    import subprocess, sys
    log.info("База %s відсутня, запускаємо prepare.py автоматично", DB_PATH)
    subprocess.run([sys.executable, "prepare.py"], check=True)

db = sqlite3.connect(DB_PATH)

cols = [row[1] for row in db.execute("PRAGMA table_info(customers)").fetchall()]
if "source" not in cols:
    db.execute("ALTER TABLE customers ADD COLUMN source TEXT DEFAULT 'kaggle'")
    db.commit()
    log.info("Додано колонку source до таблиці customers")

col_f1, col_f2 = st.columns(2)
with col_f1:
    geo = st.selectbox("Країна", ["усі", "France", "Germany", "Spain"])
with col_f2:
    segment = st.selectbox("Сегмент балансу", ["усі", "нульовий", "середній", "високий"])

query = "SELECT rowid AS id, * FROM customers WHERE 1=1"
params = []

if geo != "усі":
    query += " AND geography = ?"
    params.append(geo)
if segment != "усі":
    query += " AND balance_segment = ?"
    params.append(segment)

df_filtered = pd.read_sql(query, db, params=params)
log.info("Застосовано фільтри: country=%s, segment=%s, знайдено=%s", geo, segment, len(df_filtered))

if df_filtered.empty:
    log.warning("Фільтр нічого не знайшов: country=%s, segment=%s", geo, segment)
    st.warning("За обраними фільтрами записів не знайдено.")
else:
    st.dataframe(df_filtered, use_container_width=True)
    csv_data = df_filtered.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="Скачати CSV",
        data=csv_data,
        file_name="customers_filtered.csv",
        mime="text/csv",
        on_click=lambda: log.info("Завантажено CSV (рядків: %s)", len(df_filtered)),
    )

st.divider()

st.header("Аналітичні запитання")

st.subheader("1. Скільки клієнтів у кожній країні?")
q1 = pd.read_sql(
    "SELECT geography, COUNT(*) AS count FROM customers GROUP BY geography ORDER BY count DESC",
    db,
)

st.bar_chart(q1, x="geography", y="count")
if not q1.empty:
    top_geo_q1 = q1.iloc[0]["geography"]
    top_cnt_q1 = int(q1.iloc[0]["count"])
    total_cnt_q1 = int(q1["count"].sum())
    share_q1 = top_cnt_q1 / total_cnt_q1 * 100
    st.caption(
        f"Найбільше клієнтів у **{top_geo_q1}** — **{top_cnt_q1}** ({share_q1:.1f}% від усіх {total_cnt_q1} записів). "
        f"Решта країн представлені помітно меншими частками."
    )

st.subheader("2. Який відсоток відтоку та середній баланс за країнами?")
q2 = pd.read_sql(
    """
    SELECT geography,
           ROUND(AVG(exited) * 100, 2) AS churn_rate_pct,
           ROUND(AVG(balance), 2) AS avg_balance
    FROM customers
    GROUP BY geography
    """,
    db,
)
c1, c2 = st.columns(2)
with c1:
    st.dataframe(q2, use_container_width=True)
with c2:
    st.bar_chart(q2, x="geography", y="churn_rate_pct")
if not q2.empty:
    max_churn = q2.loc[q2["churn_rate_pct"].idxmax()]
    min_churn = q2.loc[q2["churn_rate_pct"].idxmin()]
    st.caption(
        f"Найвищий відтік у **{max_churn['geography']}** — **{max_churn['churn_rate_pct']:.2f}%** "
        f"(середній баланс **{max_churn['avg_balance']:,.0f}**), а найнижчий — у **{min_churn['geography']}** "
        f"(**{min_churn['churn_rate_pct']:.2f}%**)."
    )

st.subheader("3. Топ-10 клієнтів із найвищим балансом серед тих, хто пішов")
q3 = pd.read_sql(
    """
    SELECT geography, gender, age, numofproducts, balance, estimatedsalary
    FROM customers
    WHERE exited = 1
    ORDER BY balance DESC
    LIMIT 10
    """,
    db,
)
st.dataframe(q3, use_container_width=True)
if not q3.empty:
    max_bal = q3["balance"].max()
    avg_age_top = q3["age"].mean()
    top_geo_q3 = q3["geography"].mode().iloc[0]
    st.caption(
        f"Максимальний баланс серед клієнтів, які пішли, становить **{max_bal:,.0f}**. "
        f"Середній вік у топ-10 — **{avg_age_top:.1f}** років, найчастіше зустрічається країна **{top_geo_q3}**."
    )

st.subheader("4. Які числові показники найсильніше пов'язані з відтоком?")
df_all = pd.read_sql("SELECT * FROM customers", db)
corr_series = (
    df_all.select_dtypes(include="number")
    .corr()["exited"]
    .drop("exited")
    .sort_values(ascending=False)
)
corr_df = corr_series.reset_index()
corr_df.columns = ["indicator", "correlation"]
st.bar_chart(corr_df, x="indicator", y="correlation")
if not corr_df.empty:
    pos = corr_df.iloc[0]
    neg = corr_df.iloc[-1]
    st.caption(
        f"Найсильніший додатний зв'язок із відтоком має **`{pos['indicator']}`** (**{pos['correlation']:.3f}**). "
        f"Найсильніший від'ємний зв'язок — **`{neg['indicator']}`** (**{neg['correlation']:.3f}**)."
    )

st.divider()

st.header("Додати нового клієнта")

with st.form("add_customer"):
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        new_geo = st.selectbox("Країна", ["France", "Germany", "Spain"])
        new_gender = st.selectbox("Стать", ["Female", "Male"])
    with col_b:
        new_age = st.number_input("Вік", min_value=0, max_value=120, value=35)
        new_balance = st.number_input("Баланс", value=50000.0, step=1000.0)
    with col_c:
        new_products = st.slider("Кількість продуктів", 1, 4, 1)
        new_active = st.selectbox("Активний клієнт?", [1, 0], format_func=lambda x: "Так (1)" if x == 1 else "Ні (0)")
        new_exited = st.selectbox("Пішов із банку?", [0, 1], format_func=lambda x: "Ні (0)" if x == 0 else "Так (1)")

    submitted = st.form_submit_button("Додати")

if submitted:
    if new_age < 18 or new_age > 100:
        log.warning("Некоректний ввід віку: %s", new_age)
        st.error("Вік має бути від 18 до 100 років.")
    elif new_balance < 0:
        log.warning("Некоректний ввід балансу: %s", new_balance)
        st.error("Баланс не може бути від'ємним.")
    else:
        if new_balance == 0:
            new_segment = "нульовий"
        elif new_balance <= 100000:
            new_segment = "середній"
        else:
            new_segment = "високий"

        try:
            db.execute(
                """
                INSERT INTO customers
                (geography, gender, age, balance, numofproducts, isactivemember, exited, balance_segment, source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_geo,
                    new_gender,
                    int(new_age),
                    float(new_balance),
                    int(new_products),
                    int(new_active),
                    int(new_exited),
                    new_segment,
                    "user",
                ),
            )
            db.commit()
            log.info("Додано клієнта (source=user): geo=%s, age=%s, balance=%s", new_geo, new_age, new_balance)
            st.success("Клієнта додано! Оновіть сторінку або змініть фільтр, щоб побачити його в таблиці.")
        except sqlite3.Error as e:
            log.exception("Помилка бази при додаванні клієнта: %s", e)
            st.error("Не вдалося зберегти запис у базу даних.")

st.subheader("Видалити доданого клієнта")
user_rows = pd.read_sql(
    "SELECT rowid AS id, geography, gender, age, balance, exited FROM customers WHERE source = 'user'",
    db,
)

if user_rows.empty:
    st.caption("Записів, доданих вручну (`source = 'user'`), поки немає.")
else:
    st.dataframe(user_rows, use_container_width=True)
    selected_id = st.selectbox("Оберіть ID запису для видалення", user_rows["id"].tolist())
    if st.button("Видалити обраний запис"):
        try:
            db.execute("DELETE FROM customers WHERE rowid = ? AND source = 'user'", (int(selected_id),))
            db.commit()
            log.info("Видалено запис користувача з id=%s", selected_id)
            st.success(f"Запис #{selected_id} видалено.")
            st.rerun()
        except sqlite3.Error as e:
            log.exception("Помилка бази при видаленні запису id=%s: %s", selected_id, e)
            st.error("Не вдалося видалити запис із бази даних.")

db.close()

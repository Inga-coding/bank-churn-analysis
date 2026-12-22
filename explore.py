# %%
import sqlite3
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
csv_path = BASE_DIR / "Churn_Modelling.csv"

if not csv_path.exists():
    raise FileNotFoundError(f"Не знайдено файл {csv_path}")

df = pd.read_csv(csv_path)
print("Перші 5 рядків CSV:")
print(df.head(), "\n")

# %%
df.info()

# %%
print("Пропуски:\n", df.isna().sum(), "\n")
print("Дублікати:", df.duplicated().sum(), "\n")
print("Опис числових колонок:\n", df.describe(), "\n")

# %%
db_path = BASE_DIR / "churn.db"
if not db_path.exists():
    raise FileNotFoundError(f"Не знайдено базу {db_path}. Спочатку запустіть prepare.py.")

db = sqlite3.connect(db_path)

try:
    print("Розподіл за balance_segment:")
    print(
        pd.read_sql(
            "SELECT balance_segment, COUNT(*) AS n FROM customers GROUP BY balance_segment",
            db,
        ),
        "\n",
    )

    # 1. Розподіл: яка кількість клієнтів у кожній країні
    q1 = pd.read_sql(
        "SELECT geography, COUNT(*) AS n FROM customers GROUP BY geography ORDER BY n DESC",
        db,
    )
    print("1. Розподіл за країнами:")
    print(q1, "\n")

    # 2. Порівняння груп: відток (%) і середній баланс за країнами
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
    print("2. Порівняння груп (країни):")
    print(q2, "\n")

    # 3. Топ-10 клієнтів із найвищим балансом серед тих, хто пішов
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
    print("3. Топ-10 за балансом серед тих, хто пішов:")
    print(q3, "\n")

    # 4. Зв'язок числових показників із відтоком (exited)
    df_db = pd.read_sql("SELECT * FROM customers", db)
    print("4. Кореляція з exited:")
    print(df_db.select_dtypes(include="number").corr()["exited"].sort_values(ascending=False))
finally:
    db.close()

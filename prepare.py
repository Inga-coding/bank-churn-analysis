import logging
import os
import sqlite3
import pandas as pd

logging.basicConfig(
    filename="app.log",
    encoding="utf-8",
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
)
log = logging.getLogger("prepare")

csv_file = "Churn_Modelling.csv"

if not os.path.exists(csv_file):
    log.error("Не знайдено файл %s", csv_file)
    print(f"Не знайдено {csv_file}. Покладіть його у папку проєкту.")
    exit()

df = pd.read_csv(csv_file)

# Прибираємо технічні колонки, які не потрібні для аналітики
drop_cols = [c for c in ["RowNumber", "CustomerId", "Surname"] if c in df.columns]
if drop_cols:
    df = df.drop(columns=drop_cols)
    log.info("Видалено колонки: %s", ", ".join(drop_cols))

# Приводимо назви колонок до нижнього регістру з підкресленням
df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")

num_cols = [
    "creditscore",
    "age",
    "tenure",
    "balance",
    "numofproducts",
    "hascrcard",
    "isactivemember",
    "estimatedsalary",
    "exited",
]
for col in num_cols:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

before = len(df)
df = df.dropna()
log.info("Видалено рядків із пропусками: %s", before - len(df))

before = len(df)
df = df.drop_duplicates()
log.info("Видалено дублікатів: %s", before - len(df))

before = len(df)
df = df[(df["age"] >= 18) & (df["age"] <= 100) & (df["balance"] >= 0)]
log.info("Видалено рядків із неможливими значеннями: %s", before - len(df))


def balance_segment(balance):
    if balance == 0:
        return "нульовий"
    elif balance <= 100000:
        return "середній"
    else:
        return "високий"


df["balance_segment"] = df["balance"].apply(balance_segment)
log.info("Додано колонку balance_segment")

db = sqlite3.connect("churn.db")
df.to_sql("customers", db, if_exists="replace", index=False)
db.close()
log.info("Збережено рядків у таблицю customers: %s", len(df))
print(f"Готово! У базі churn.db збережено {len(df)} рядків.")
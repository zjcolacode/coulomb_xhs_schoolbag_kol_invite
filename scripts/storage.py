import os
import pandas as pd
from datetime import datetime


def append_row(path: str, row: dict):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df = pd.DataFrame([row])
    header = not os.path.exists(path)
    df.to_csv(path, mode="a", header=header, index=False, encoding="utf-8-sig")


def load_existing_names(path: str) -> set:
    if not os.path.exists(path):
        return set()

    df = pd.read_csv(path)
    if "blogger_name" not in df.columns:
        return set()

    return set(df["blogger_name"].dropna().astype(str).tolist())


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

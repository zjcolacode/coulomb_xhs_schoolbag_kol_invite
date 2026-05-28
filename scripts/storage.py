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


def update_invite_status(path: str, blogger_name: str, new_status: str, extra: dict = None):
    """更新 CSV 中指定博主的 invite_status"""
    if not os.path.exists(path):
        return False

    df = pd.read_csv(path)
    if "blogger_name" not in df.columns:
        return False

    mask = df["blogger_name"] == blogger_name
    if not mask.any():
        return False

    df.loc[mask, "invite_status"] = new_status

    if extra:
        for k, v in extra.items():
            df.loc[mask, k] = v

    df.to_csv(path, index=False, encoding="utf-8-sig")
    return True


def load_pending_invites(path: str) -> list:
    """读取待邀约博主列表（invite_status == auto_invite_candidate_only）"""
    if not os.path.exists(path):
        return []

    df = pd.read_csv(path)
    if "invite_status" not in df.columns:
        return []

    pending = df[df["invite_status"] == "auto_invite_candidate_only"]
    return pending.to_dict(orient="records")

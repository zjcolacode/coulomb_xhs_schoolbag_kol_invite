from pathlib import Path
import pandas as pd


def read_csv(path):
    p = Path(path)
    if not p.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(p)
    except Exception:
        return pd.DataFrame()


def print_table(title, df, cols):
    print(f"\n=== {title} ===")
    print(f"记录数：{len(df)}")

    if len(df) == 0:
        return

    use_cols = [c for c in cols if c in df.columns]
    print(df[use_cols].to_string(index=False))


def main():
    candidates = read_csv("data/candidates.csv")
    invited = read_csv("data/invited_bloggers.csv")
    review = read_csv("data/review_bloggers.csv")
    skipped = read_csv("data/skipped_bloggers.csv")

    print("\n==============================")
    print("Coulomb 小红书蒲公英筛选结果汇总")
    print("==============================")

    print(f"全部候选数量：{len(candidates)}")
    print(f"自动邀约候选数量：{len(invited)}")
    print(f"人工复核数量：{len(review)}")
    print(f"跳过数量：{len(skipped)}")

    cols = [
        "blogger_name",
        "fans_count",
        "graphic_price",
        "video_price",
        "suggested_cooperation_type",
        "suggested_cooperation_price",
        "read_median",
        "interaction_median",
        "score",
        "decision",
        "decision_reason",
        "invite_status",
        "screenshot",
    ]

    print_table("自动邀约候选 invited_bloggers.csv", invited, cols)
    print_table("人工复核 review_bloggers.csv", review, cols)
    print_table("跳过 skipped_bloggers.csv", skipped, cols)

    print("\n=== CSV 文件路径 ===")
    print("全部候选：/home/admin/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite/data/candidates.csv")
    print("自动邀约候选：/home/admin/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite/data/invited_bloggers.csv")
    print("人工复核：/home/admin/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite/data/review_bloggers.csv")
    print("跳过：/home/admin/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite/data/skipped_bloggers.csv")


if __name__ == "__main__":
    main()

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

    # 邀约状态统计
    if "invite_status" in invited.columns:
        submitted = invited[invited["invite_status"].isin(["submitted", "submitted_unconfirmed"])]
        failed = invited[invited["invite_status"] == "failed"]
        duplicate = invited[invited["invite_status"] == "duplicate"]
        blocked = invited[invited["invite_status"] == "blocked"]
        pending = invited[invited["invite_status"] == "auto_invite_candidate_only"]

        print(f"\n--- 邀约执行状态 ---")
        print(f"已提交邀约：{len(submitted)}")
        print(f"邀约失败：{len(failed)}")
        print(f"重复邀约：{len(duplicate)}")
        print(f"安全终止：{len(blocked)}")
        print(f"待邀约：{len(pending)}")

        if len(failed) > 0 and "error" in failed.columns:
            print(f"\n--- 失败原因 ---")
            for _, row in failed.iterrows():
                print(f"  - {row.get('blogger_name', '未知')}: {row.get('error', '无')}")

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
        "invite_time",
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

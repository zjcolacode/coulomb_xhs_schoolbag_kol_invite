import argparse
import subprocess
import sys
from pathlib import Path

from chrome_manager import ensure_chrome_ready


ROOT = Path(__file__).resolve().parents[1]


def run_cmd(cmd):
    print("\n执行命令：")
    print(" ".join(cmd))
    print("-" * 60)

    result = subprocess.run(
        cmd,
        cwd=str(ROOT),
        text=True,
    )

    if result.returncode != 0:
        raise RuntimeError(f"命令执行失败：{' '.join(cmd)}")


def clean_outputs():
    targets = [
        "data/candidates.csv",
        "data/invited_bloggers.csv",
        "data/skipped_bloggers.csv",
        "data/review_bloggers.csv",
    ]

    for t in targets:
        p = ROOT / t
        if p.exists():
            p.unlink()

    detail_dir = ROOT / "data/detail_texts"
    if detail_dir.exists():
        for f in detail_dir.glob("*"):
            f.unlink()

    screenshot_dir = ROOT / "screenshots"
    if screenshot_dir.exists():
        for f in screenshot_dir.glob("*.png"):
            f.unlink()

    print("已清理旧 CSV、详情文本和截图")


def run_invite_mode(args):
    """邀约模式：读取筛选结果，执行批量邀约"""
    print("\n==============================")
    print("Coulomb 蒲公英自动邀约模式")
    print("==============================")

    cmd = [
        "python3",
        "scripts/invite.py",
    ]

    if args.max_invite:
        cmd.extend(["--max", str(args.max_invite)])

    if args.dry_run:
        cmd.append("--dry-run")

    run_cmd(cmd)

    run_cmd([
        "python3",
        "scripts/summarize_results.py",
    ])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--clean", action="store_true", default=True)
    parser.add_argument("--no-clean", action="store_true")
    parser.add_argument("--submit", action="store_true")
    parser.add_argument("--invite", action="store_true", help="邀约模式：对筛选结果发起邀约")
    parser.add_argument("--max-invite", type=int, default=None, help="本次最大邀约数量")
    parser.add_argument("--dry-run", action="store_true", help="干跑模式，不实际提交邀约")
    args = parser.parse_args()

    if not ensure_chrome_ready():
        print("Chrome 9222 无法启动，请手动检查 google-chrome 是否可用")
        sys.exit(1)

    # 邀约模式
    if args.invite:
        run_invite_mode(args)
        return

    # 筛选模式（原有逻辑）
    print("==============================")
    print("Coulomb 蒲公英自动筛选一键任务")
    print("==============================")

    if args.no_clean:
        print("保留旧数据，不清理")
    else:
        clean_outputs()

    if args.submit:
        print("当前是正式提交模式，将允许提交邀约")
        run_cmd([
            "python3",
            "scripts/run.py",
            "--mode",
            "prod",
            "--limit",
            str(args.limit),
            "--submit",
        ])
    else:
        print("当前是测试筛选模式：只筛选可自动邀约博主，不进入邀约表单，不提交")
        run_cmd([
            "python3",
            "scripts/run.py",
            "--mode",
            "test",
            "--limit",
            str(args.limit),
            "--no-submit",
        ])

    run_cmd([
        "python3",
        "scripts/summarize_results.py",
    ])


if __name__ == "__main__":
    main()

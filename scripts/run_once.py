import argparse
import subprocess
import sys
from pathlib import Path

from chrome_manager import ensure_chrome_ready


ROOT = Path(__file__).resolve().parents[1]


def _check_dependencies() -> list:
    """检查关键 Python 依赖是否已安装，返回缺失包列表。"""
    missing = []
    checks = [
        ("openai", "openai"),
        ("PIL", "Pillow"),
        ("yaml", "pyyaml"),
        ("playwright", "playwright"),
        ("pandas", "pandas"),
        ("requests", "requests"),
    ]
    for mod, pkg in checks:
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    return missing


def preflight():
    """启动前环境自检：依赖安装 + Chrome 调试端口 + 配置文件。

    在首次使用 / 全新环境上能自动完成准备，避免手动跑 pip install。
    仅需人工介入的环节：扫码登录小红书蒲公英（在自动弹出的 Chrome 中扫码）。
    """
    print("==============================")
    print("[Preflight] 环境自检")
    print("==============================")

    # 1. 检查依赖，缺失则自动 pip install
    missing = _check_dependencies()
    if missing:
        print(f"[Preflight] 检测到缺失依赖：{missing}")
        print("[Preflight] 自动执行：pip3 install -r requirements.txt ...")
        try:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")],
                check=True,
                cwd=str(ROOT),
            )
            still_missing = _check_dependencies()
            if still_missing:
                print(f"❌ 依赖安装后仍缺失：{still_missing}，请手动检查 requirements.txt")
                sys.exit(1)
            print("[Preflight] 依赖安装完成")
        except subprocess.CalledProcessError as e:
            print(f"❌ pip install 失败：{e}")
            print("   请手动跑：pip3 install -r requirements.txt")
            sys.exit(1)
    else:
        print("[Preflight] Python 依赖齐全")

    # 2. 检查配置文件 + API Key（在这里提前发现，避免启动 Chrome 后才报错）
    try:
        # 延迟 import，避免依赖安装前加载 run.py
        sys.path.insert(0, str(ROOT / "scripts"))
        from run import load_config, resolve_api_key  # type: ignore
        config = load_config()
        api_key = resolve_api_key(config)
        if not api_key:
            env_name = (config.get("bailian", {}) or {}).get("api_key_env", "BAILIAN_API_KEY")
            print("❌ 未找到百炼 API Key，LLM 无法调用。")
            print("   请二选一配置：")
            print("   【推荐】cp config.local.example.yaml config.local.yaml 后填入 bailian.api_key")
            print(f"   【或者】export {env_name}=<你的百炼 API Key>")
            sys.exit(2)
        print("[Preflight] 百炼 API Key 已读取")
    except SystemExit:
        raise
    except Exception as e:
        print(f"❌ 配置加载失败：{e}")
        sys.exit(1)

    # 3. 检查 Chrome 9222，不在线则自动拉起（拉起后会打开小红书蒲公英首页供扫码）
    if not ensure_chrome_ready():
        print("❌ Chrome 9222 无法启动，请手动检查 google-chrome 是否可用")
        sys.exit(1)

    print("[Preflight] 自检通过\n")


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


def clean_outputs(clear_cache: bool = False):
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

    if clear_cache:
        cache_dir = ROOT / "data/llm_cache"
        if cache_dir.exists():
            cnt = 0
            for f in cache_dir.glob("*.json"):
                f.unlink()
                cnt += 1
            print(f"已清理 LLM 结果缓存 {cnt} 个")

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
    parser.add_argument("--clear-cache", action="store_true", help="同时清理 LLM 结果缓存（data/llm_cache/），强制重算")
    args = parser.parse_args()
    
    # 首次使用 / 全新环境一键准备：依赖、API Key、Chrome
    preflight()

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
        clean_outputs(clear_cache=args.clear_cache)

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

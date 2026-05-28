"""
Coulomb 蒲公英自动邀约脚本。
读取 invited_bloggers.csv 中状态为 auto_invite_candidate_only 的记录，
逐个进入博主详情页，点击发起邀约，填写话术，提交。
"""

import time
import argparse
from pathlib import Path
import yaml

from browser import connect_to_chrome, get_or_open_pgy_page
from pgy_operator import (
    assert_logged_in,
    fill_invite_form,
    navigate_to_blogger_for_invite,
    click_invite_in_list,
    submit_invite_form,
    safety_check,
)
from storage import load_pending_invites, update_invite_status, now_str


ROOT = Path(__file__).resolve().parents[1]


def load_config():
    with open(ROOT / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_invite(config: dict, max_override: int = None, dry_run_override: bool = None):
    """
    执行批量邀约。
    返回邀约结果摘要 dict。
    """
    invite_control = config.get("invite_control", {})
    max_per_batch = max_override or invite_control.get("max_per_batch", 10)
    interval_seconds = invite_control.get("interval_seconds", 30)
    dry_run = dry_run_override if dry_run_override is not None else invite_control.get("dry_run", False)

    invited_csv = str(ROOT / config["paths"]["invited_csv"])
    pgy_home_url = config["browser"]["pgy_home_url"]

    # 读取待邀约博主
    pending = load_pending_invites(invited_csv)

    if not pending:
        print("没有待邀约博主（invite_status == auto_invite_candidate_only）")
        return {"total": 0, "submitted": 0, "failed": 0, "skipped": 0}

    print(f"待邀约博主数量：{len(pending)}")
    print(f"本次最大邀约数：{max_per_batch}")
    print(f"邀约间隔：{interval_seconds} 秒")
    print(f"干跑模式：{dry_run}")
    print("-" * 60)

    # 连接 Chrome
    playwright, browser, context, page = connect_to_chrome(config["browser"]["cdp_url"])

    results = {
        "total": 0,
        "submitted": 0,
        "failed": 0,
        "skipped": 0,
        "duplicate": 0,
        "blocked": 0,
        "details": [],
    }

    try:
        page = get_or_open_pgy_page(context, pgy_home_url)
        assert_logged_in(page)
        print("已确认蒲公英登录状态")

        for i, blogger in enumerate(pending[:max_per_batch]):
            blogger_name = blogger.get("blogger_name", f"未知_{i}")
            results["total"] += 1

            print(f"\n[{i + 1}/{min(len(pending), max_per_batch)}] 处理博主：{blogger_name}")

            try:
                # 安全检查
                safety_check(page)

                submit_flag = not dry_run
                detail_page = page  # 默认使用列表页

                # 优先在列表页点击「发起邀约」，不进详情页
                try:
                    click_invite_in_list(page, blogger_name, pgy_home_url, config=config)
                    status = submit_invite_form(page, config, submit=submit_flag)
                except RuntimeError as list_err:
                    print(f"  列表页邀约失败：{list_err}，回退详情页路径")
                    detail_page = navigate_to_blogger_for_invite(
                        page, context, blogger, pgy_home_url
                    )
                    status = fill_invite_form(detail_page, blogger, config, submit=submit_flag)

                # 更新 CSV 状态
                extra = {"invite_time": now_str()}
                update_invite_status(invited_csv, blogger_name, status, extra)

                # 记录结果
                if status in ("submitted", "submitted_unconfirmed"):
                    results["submitted"] += 1
                elif status == "duplicate":
                    results["duplicate"] += 1
                elif status == "dry_run":
                    results["skipped"] += 1
                else:
                    results["failed"] += 1

                results["details"].append({
                    "blogger_name": blogger_name,
                    "status": status,
                })

                print(f"  邀约状态：{status}")

                # 关闭详情页（如果是新开的 tab）
                if detail_page is not None and detail_page != page:
                    try:
                        detail_page.close()
                    except Exception:
                        pass
                    page.bring_to_front()

            except RuntimeError as e:
                error_msg = str(e)
                print(f"  邀约失败：{error_msg}")

                # 安全相关错误，终止整个批次
                if any(w in error_msg for w in ["付款", "授权扣费", "授权扣款", "保证金", "验证码", "登录失效", "重新登录"]):
                    print("检测到安全异常，终止整个批次！")
                    results["blocked"] += 1
                    update_invite_status(invited_csv, blogger_name, "blocked", {"error": error_msg})
                    break

                results["failed"] += 1
                update_invite_status(invited_csv, blogger_name, "failed", {"error": error_msg})
                results["details"].append({
                    "blogger_name": blogger_name,
                    "status": "failed",
                    "error": error_msg,
                })

            except Exception as e:
                print(f"  未预期错误：{e}")
                results["failed"] += 1
                update_invite_status(invited_csv, blogger_name, "failed", {"error": str(e)})
                results["details"].append({
                    "blogger_name": blogger_name,
                    "status": "failed",
                    "error": str(e),
                })

            # 间隔等待
            if i < min(len(pending), max_per_batch) - 1:
                print(f"  等待 {interval_seconds} 秒...")
                time.sleep(interval_seconds)

    finally:
        playwright.stop()

    # 输出摘要
    print("\n" + "=" * 60)
    print("邀约批次执行完成")
    print("=" * 60)
    print(f"处理总数：{results['total']}")
    print(f"提交成功：{results['submitted']}")
    print(f"重复邀约：{results['duplicate']}")
    print(f"失败数量：{results['failed']}")
    print(f"跳过/干跑：{results['skipped']}")
    print(f"安全终止：{results['blocked']}")

    if results["details"]:
        print("\n明细：")
        for d in results["details"]:
            status_str = d["status"]
            if "error" in d:
                status_str += f" ({d['error'][:50]})"
            print(f"  - {d['blogger_name']}: {status_str}")

    return results


def main():
    parser = argparse.ArgumentParser(description="Coulomb 蒲公英自动邀约")
    parser.add_argument("--max", type=int, default=None, help="本次最大邀约数量")
    parser.add_argument("--dry-run", action="store_true", help="干跑模式，不实际提交")
    args = parser.parse_args()

    config = load_config()

    dry_run = args.dry_run or config.get("invite_control", {}).get("dry_run", False)

    run_invite(config, max_override=args.max, dry_run_override=dry_run)


if __name__ == "__main__":
    main()

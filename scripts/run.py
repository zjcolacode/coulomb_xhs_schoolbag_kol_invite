import argparse
import os
import sys
from pathlib import Path
import yaml

from browser import connect_to_chrome, get_or_open_pgy_page
from pgy_operator import (
    assert_logged_in,
    go_to_find_blogger,
    apply_filters,
    collect_blogger_cards,
    open_blogger_detail,
    return_to_list_page,
    collect_recent_notes,
    extract_detail_metrics,
    fill_invite_form,
)
from analyzer import analyze_blogger
from scorer import calculate_score, should_invite
from storage import append_row, now_str, load_existing_names


ROOT = Path(__file__).resolve().parents[1]


def _deep_merge(base: dict, override: dict) -> dict:
    """递归合并 override 到 base，同名键以 override 为准。"""
    result = dict(base) if base else {}
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def load_config():
    """加载 config.yaml，如果 config.local.yaml 存在则深度 merge 覆盖。

    优先级：config.local.yaml > config.yaml（适合存放仅本地生效的敏感信息、API Key 等）。
    """
    with open(ROOT / "config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    local_path = ROOT / "config.local.yaml"
    if local_path.exists():
        with open(local_path, "r", encoding="utf-8") as f:
            local = yaml.safe_load(f) or {}
        cfg = _deep_merge(cfg, local)
    return cfg


def resolve_api_key(config: dict) -> str:
    """读取百炼 API Key，优先级：环境变量 > config.bailian.api_key。"""
    bailian_cfg = (config or {}).get("bailian", {}) or {}
    env_name = bailian_cfg.get("api_key_env", "BAILIAN_API_KEY")
    return os.environ.get(env_name) or (bailian_cfg.get("api_key") or "").strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["test", "prod"], default="test")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--submit", action="store_true")
    parser.add_argument("--no-submit", action="store_true")

    args = parser.parse_args()

    config = load_config()
    submit = args.submit and not args.no_submit

    # Fail-fast：LLM 服务必须可用才启动浏览器流程，避免跑完数十秒中间才报 API Key 未设置
    api_key = resolve_api_key(config)
    if not api_key:
        env_name = (config.get("bailian", {}) or {}).get("api_key_env", "BAILIAN_API_KEY")
        print("❌ 未找到百炼 API Key，LLM 无法调用。")
        print("   请二选一配置：")
        print("   【推荐】在 config.local.yaml 填入 bailian.api_key（已 gitignore）")
        print(f"   【或者】export {env_name}=<你的百炼 API Key>")
        sys.exit(2)
    # 将 Key 注入环境变量（保留现有依赖 env 的调用路径不变）
    env_name = (config.get("bailian", {}) or {}).get("api_key_env", "BAILIAN_API_KEY")
    os.environ[env_name] = api_key

    invited_csv = str(ROOT / config["paths"]["invited_csv"])
    skipped_csv = str(ROOT / config["paths"]["skipped_csv"])
    review_csv = str(ROOT / config["paths"]["review_csv"])
    candidates_csv = str(ROOT / config["paths"]["candidates_csv"])
    screenshots_dir = str(ROOT / config["paths"]["screenshots_dir"])

    already_invited = load_existing_names(invited_csv)

    playwright, browser, context, page = connect_to_chrome(config["browser"]["cdp_url"])

    try:
        page = get_or_open_pgy_page(context, config["browser"]["pgy_home_url"])

        print("当前页面标题：", page.title())
        print("当前页面URL：", page.url)

        assert_logged_in(page)
        print("已确认蒲公英登录状态")

        try:
            go_to_find_blogger(page)
            print("已点击找博主")
        except Exception as e:
            print("点击找博主失败，但继续读取当前页面。原因：", e)

        apply_filters(page, config)

        # P1：组装 exclude_names = invited 已邀约 + skipped 已跳过 + candidates 已采集（受 config 控制）
        exclude_names = set(already_invited)
        # 已跳过的也加上，避免反复跳同一批
        try:
            exclude_names.update(load_existing_names(skipped_csv))
        except Exception:
            pass
        if (config.get("filter", {}) or {}).get("skip_seen_from_history", False):
            try:
                exclude_names.update(load_existing_names(candidates_csv))
            except Exception as e:
                print(f"读取 candidates.csv 历史失败（忽略）：{e}")

        bloggers = collect_blogger_cards(
            page,
            args.limit,
            config=config,
            exclude_names=exclude_names,
        )
        print(f"采集候选数量：{len(bloggers)}")

        invited_count = 0

        for blogger in bloggers:
            blogger_name = blogger["blogger_name"]

            if blogger_name in already_invited:
                append_row(skipped_csv, {
                    "blogger_name": blogger_name,
                    "reason": "历史已邀约",
                    "time": now_str()
                })
                continue

            list_page = page
            detail_page = open_blogger_detail(list_page, blogger)

            # 判定详情页是否真的打开成功（URL 必须包含 blogger-detail）
            is_real_detail = False
            try:
                if detail_page and detail_page.url and "blogger-detail" in detail_page.url:
                    is_real_detail = True
                    blogger["profile_url"] = detail_page.url
                    print(f"已回写详情页 URL：{detail_page.url[:80]}...")
            except Exception:
                pass

            notes = collect_recent_notes(
                detail_page,
                limit=config["checking"]["recent_notes_to_check"],
                screenshot_dir=screenshots_dir,
                blogger_name=blogger_name
            )

            # 只有真正进入详情页时，才用详情页文本覆盖列表页已采集的数据
            detail_metrics = {}
            if is_real_detail:
                detail_metrics = extract_detail_metrics(notes["notes_text"])
                for k, v in detail_metrics.items():
                    if v is not None:
                        blogger[k] = v
            else:
                print(f"未进入真实详情页，沿用列表页已采集数据（fans={blogger.get('fans_count')}, price={blogger.get('graphic_price')}）")

            # 把近期笔记标题拼进分析文本，提高场景判断准确度
            recent_titles_list = detail_metrics.get("recent_note_titles") or []
            recent_titles_text = "\n".join(recent_titles_list)
            analysis_text = (notes["notes_text"] or "") + "\n" + recent_titles_text

            analysis = analyze_blogger(
                analysis_text,
                notes["screenshots"],
                config,
                blogger_name=blogger_name,
                recent_titles=recent_titles_list,
            )

            page = return_to_list_page(detail_page, list_page)
            score = calculate_score(blogger, analysis)
            ok, reason, decision = should_invite(blogger, analysis, score, config)

            row = {
                "blogger_name": blogger_name,
                "profile_url": blogger.get("profile_url"),
                "fans_count": blogger.get("fans_count"),
                "graphic_price": blogger.get("graphic_price"),
                "video_price": blogger.get("video_price"),
                "read_median": blogger.get("read_median"),
                "interaction_median": blogger.get("interaction_median"),
                "recent_note_titles": " | ".join(blogger.get("recent_note_titles") or []),
                "suggested_cooperation_type": blogger.get("suggested_cooperation_type"),
                "suggested_cooperation_price": blogger.get("suggested_cooperation_price"),
                "has_child": analysis.get("has_child"),
                "estimated_height_range": analysis.get("estimated_height_range"),
                "height_match": analysis.get("height_match"),
                "height_confidence": analysis.get("height_confidence"),
                "score": score.get("total_score"),
                "decision": decision,
                "decision_reason": reason,
                "screenshot": ",".join(notes["screenshots"]),
                "time": now_str()
            }

            append_row(candidates_csv, row)

            if ok:
                if submit:
                    invite_status = fill_invite_form(page, blogger, config, submit=True)
                else:
                    invite_status = "auto_invite_candidate_only"
                row["invite_status"] = invite_status
                append_row(invited_csv, row)
                invited_count += 1
                print(f"可自动邀约候选：{blogger_name}，状态：{invite_status}")
            else:
                row["skip_reason"] = reason

                if decision == "review":
                    append_row(review_csv, row)
                    print(f"进入人工复核：{blogger_name}，原因：{reason}")
                else:
                    append_row(skipped_csv, row)
                    print(f"跳过：{blogger_name}，原因：{reason}")

        print("")
        print("任务完成")
        print("模式：", args.mode)
        print("目标数量：", args.limit)
        print("是否提交：", submit)
        print("成功填写/邀约数量：", invited_count)
        print("候选记录：", candidates_csv)
        print("邀约记录：", invited_csv)
        print("跳过记录：", skipped_csv)

    finally:
        playwright.stop()


if __name__ == "__main__":
    main()

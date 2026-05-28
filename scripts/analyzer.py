"""
博主分析模块。
调用 LLM（qwen3.6-plus）做一次综合多模态判断。
失败时返回完整结构 + _llm_failed 标记，由 scorer.should_invite 接管走人工复核。
"""

from pathlib import Path

from llm_client import analyze_blogger_with_llm


def _failed_result(error: str) -> dict:
    """失败返回与成功同构的 dict，避免下游 CSV 出现 None 串。"""
    return {
        "_llm_failed": True,
        "error": error[:200] if error else "未知错误",
        "has_child": False,
        "height_match": False,
        "height_confidence": 0.0,
        "estimated_height_range": "未知",
        "content_match_score": 0,
        "height_match_score": 0,
        "schoolbag_scene_score": 0,
        "evidence": "",
    }


def _pick_main_screenshot(screenshots: list, blogger_name: str) -> str:
    """优先选主页截图 {name}_page.png，其次选 _page 后缀，都没有才退到第一张。"""
    if not screenshots:
        return ""
    page_marker = "_page.png"
    # 1. 名字完全匹配
    for s in screenshots:
        if s and Path(s).name == f"{blogger_name}_page.png":
            return s
    # 2. 后缀匹配
    for s in screenshots:
        if s and s.endswith(page_marker):
            return s
    # 3. 退到第一张
    return screenshots[0] or ""


def analyze_blogger(
    notes_text: str,
    screenshots: list,
    config: dict,
    blogger_name: str = "",
    recent_titles: list = None,
) -> dict:
    """
    入口签名兼容旧版（notes_text, screenshots, config 必传），
    新增可选参数 blogger_name / recent_titles 用于 LLM 上下文增强。

    成功：返回 analysis dict（与 LLM 输出同构）
    失败：返回完整 dict + _llm_failed=True
    """
    screenshot_path = _pick_main_screenshot(screenshots or [], blogger_name or "")

    if not screenshot_path:
        return _failed_result("缺少博主详情页截图，无法做视觉判断")

    try:
        return analyze_blogger_with_llm(
            notes_text=notes_text or "",
            screenshot_path=screenshot_path,
            blogger_name=blogger_name or "未知博主",
            recent_titles=recent_titles or [],
            config=config,
        )
    except Exception as e:
        print(f"  [LLM] 分析失败：{e}")
        return _failed_result(str(e))

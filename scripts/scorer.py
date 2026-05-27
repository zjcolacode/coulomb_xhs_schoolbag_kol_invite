def calculate_score(blogger: dict, analysis: dict) -> dict:
    content_score = analysis.get("content_match_score", 0)
    height_score = analysis.get("height_match_score", 0)
    scene_score = analysis.get("schoolbag_scene_score", 0)
    data_score = blogger.get("data_score", 10)
    price_score = blogger.get("price_score", 10)

    total = content_score + height_score + scene_score + data_score + price_score

    return {
        "content_match_score": content_score,
        "height_match_score": height_score,
        "schoolbag_scene_score": scene_score,
        "data_performance_score": data_score,
        "price_score": price_score,
        "total_score": total
    }


def choose_cooperation_type(blogger: dict, config: dict):
    """
    根据预算选择合作类型。
    规则：
    - 图文≤1000，优先选择图文
    - 如果图文不符合但视频≤1000，选择视频
    - 两个都超预算，跳过
    """
    max_graphic = config["budget"]["max_graphic_price"]
    max_video = config["budget"]["max_video_price"]

    graphic_price = blogger.get("graphic_price")
    video_price = blogger.get("video_price")

    graphic_ok = graphic_price is not None and graphic_price <= max_graphic
    video_ok = video_price is not None and video_price <= max_video

    if graphic_ok:
        return "图文笔记一口价", graphic_price

    if video_ok:
        return "视频笔记一口价", video_price

    if graphic_price is None and video_price is None:
        return None, None

    return None, None


def should_invite(blogger: dict, analysis: dict, score: dict, config: dict):
    """
    返回：
    - True/False：是否进入自动邀约
    - reason：原因
    - decision：invite / review / skip
    """
    min_conf = config["checking"]["min_height_confidence"]
    auto_score = config["checking"]["auto_invite_score"]
    review_score = config["checking"].get("manual_review_score_min", 70)

    total_score = score.get("total_score", 0)

    cooperation_type, cooperation_price = choose_cooperation_type(blogger, config)
    blogger["suggested_cooperation_type"] = cooperation_type
    blogger["suggested_cooperation_price"] = cooperation_price

    graphic_price = blogger.get("graphic_price")
    video_price = blogger.get("video_price")

    # 只有当两个报价都明确超预算，才跳过
    if cooperation_type is None:
        if graphic_price is not None or video_price is not None:
            return False, "图文和视频报价均超过预算", "skip"
        else:
            return False, "未能读取合作报价", "review"

    if not analysis.get("has_child", False):
        return False, "未确认出现孩子/亲子内容", "skip"

    if not analysis.get("height_match", False):
        return False, "未确认孩子身高匹配120~140cm", "skip"

    if analysis.get("height_confidence", 0) < min_conf:
        return False, "身高判断置信度不足", "skip"

    if total_score >= auto_score:
        return True, f"符合自动邀约条件，建议合作类型：{cooperation_type}，报价：{cooperation_price}", "invite"

    if total_score >= review_score:
        return False, f"进入人工复核候选池，建议合作类型：{cooperation_type}，报价：{cooperation_price}", "review"

    return False, "总评分不足", "skip"

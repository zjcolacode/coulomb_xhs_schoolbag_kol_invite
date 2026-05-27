import re


def rule_based_text_analysis(text: str) -> dict:
    text = text or ""

    child_keywords = [
        "孩子", "娃", "宝宝", "萌娃", "小学生", "学生", "上学", "开学",
        "一年级", "二年级", "三年级", "四年级", "母婴", "亲子", "儿童"
    ]

    schoolbag_keywords = [
        "书包", "护脊", "减负", "学习用品", "文具",
        "校园", "上学", "开学", "小学生", "学生用品",
        "儿童出行", "儿童夏日出行", "儿童好物", "儿童用品",
        "遛娃", "带娃", "儿童手机", "儿童桌游", "亲子出行"
    ]

    exact_height_keywords = [
        "120cm", "125cm", "130cm", "135cm", "140cm",
        "120厘米", "125厘米", "130厘米", "135厘米", "140厘米"
    ]

    age_grade_keywords = [
        "6-12岁", "6到12岁", "7岁", "8岁", "9岁", "10岁",
        "一年级", "二年级", "三年级", "四年级", "小学生"
    ]

    has_child = any(k in text for k in child_keywords)
    scene_match = any(k in text for k in schoolbag_keywords)
    exact_height_match = any(k in text for k in exact_height_keywords)
    age_grade_match = any(k in text for k in age_grade_keywords)

    if exact_height_match:
        height_match = True
        height_confidence = 0.85
        estimated_height_range = "120~140cm"
        height_score = 28
        evidence = "文本中出现明确身高关键词"
    elif age_grade_match:
        height_match = True
        height_confidence = 0.72
        estimated_height_range = "可能处于120~140cm，需结合近期笔记图片复核"
        height_score = 22
        evidence = "文本中出现6-12岁/小学生/年级等间接证据"
    else:
        height_match = False
        height_confidence = 0.4
        estimated_height_range = "未知"
        height_score = 8
        evidence = "未发现明确身高、年龄或年级证据"

    return {
        "has_child": has_child,
        "height_match": height_match,
        "height_confidence": height_confidence,
        "estimated_height_range": estimated_height_range,
        "content_match_score": 22 if has_child else 5,
        "height_match_score": height_score,
        "schoolbag_scene_score": 20 if scene_match else 10,
        "evidence": evidence
    }


def analyze_blogger(notes_text: str, screenshots: list[str], config: dict) -> dict:
    return rule_based_text_analysis(notes_text)

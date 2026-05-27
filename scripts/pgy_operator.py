import re
from pathlib import Path


def assert_logged_in(page):
    text = page.inner_text("body", timeout=15000)

    logged_keywords = ["找博主", "我的工作台", "发起合作", "账号余额", "已选博主"]
    if any(k in text for k in logged_keywords):
        return True

    if "账号登录" in text or "登录" in text:
        raise RuntimeError("当前页面未登录小红书蒲公英，请先在 Chrome 中扫码登录")

    raise RuntimeError("无法确认蒲公英登录状态")


def go_to_find_blogger(page):
    page.bring_to_front()

    selectors = [
        "text=找博主",
        "a:has-text('找博主')",
        "button:has-text('找博主')",
        "div:has-text('找博主')"
    ]

    for selector in selectors:
        try:
            page.click(selector, timeout=5000)
            page.wait_for_timeout(5000)
            return True
        except Exception:
            pass

    raise RuntimeError("无法点击「找博主」，需要根据页面 DOM 补充选择器")


def apply_filters(page, config):
    keywords = config["keywords"]["categories"]
    search_text = " ".join(keywords[:4])

    selectors = [
        "input[placeholder*='搜索']",
        "input[placeholder*='关键词']",
        "input"
    ]

    for selector in selectors:
        try:
            box = page.locator(selector).first
            box.click(timeout=5000)
            box.fill(search_text)
            page.keyboard.press("Enter")
            page.wait_for_timeout(5000)
            print(f"已尝试搜索筛选：{search_text}")
            return True
        except Exception:
            pass

    print("未找到搜索框，将直接读取当前页面内容")
    return False


def collect_blogger_cards(page, limit: int):
    """
    蒲公英真实博主强解析版。

    当前蒲公英页面文本结构类似：
    昊宝2016.9.03
    浙江 温州市
    6-12
    萌娃
    母婴
    期待与「服装配饰」行业合作
    """

    page.bring_to_front()
    page.wait_for_timeout(5000)

    try:
        page.keyboard.press("Enter")
    except Exception:
        pass

    page.wait_for_timeout(3000)

    for _ in range(8):
        page.mouse.wheel(0, 1000)
        page.wait_for_timeout(1000)

    body_text = page.inner_text("body", timeout=15000)
    lines = [x.strip() for x in body_text.splitlines() if x.strip()]

    provinces = [
        "北京", "上海", "天津", "重庆", "河北", "山西", "辽宁", "吉林", "黑龙江",
        "江苏", "浙江", "安徽", "福建", "江西", "山东", "河南", "湖北", "湖南",
        "广东", "海南", "四川", "贵州", "云南", "陕西", "甘肃", "青海",
        "内蒙古", "广西", "西藏", "宁夏", "新疆", "香港", "澳门"
    ]

    age_tags = ["0-3", "3-6", "6-12", "12+", "12＋"]

    category_tags = [
        "母婴", "萌娃", "亲子", "教育", "学生", "学习", "校园", "儿童",
        "家庭", "生活", "服装配饰", "时尚", "美妆", "穿搭", "旅行", "探店"
    ]

    noise = {
        "首页", "找博主", "学内容", "去投放", "我的工作台", "帮助中心",
        "已选博主·3", "发起合作", "笔记博主广场", "直播博主广场",
        "试试智能找助手", "搜笔记", "搜昵称", "搜索历史", "清空",
        "同号搜索", "实验室", "热点推荐", "我的常用筛选", "行业选号助手",
        "合作目标", "营销目标", "曝光", "种草", "转化", "人群目标",
        "匹配度", "博主信息", "近期笔记", "粉丝数", "阅读中位数（日常）",
        "互动中位数（日常）", "全部报价", "操作", "重置", "存为常用筛选",
        "推荐", "智能排序", "选择展示指标", "常规剔除", "一键剔除",
        "剔除低活博主", "剔除掉粉博主", "剔除已合作博主", "剔除已邀约博主",
        "笔记关键词", "全部", "美妆", "护肤", "个人护理", "平台优选",
        "我的账户", "账号余额", "去充值", "添加合作", "发起邀约", "合作", "查看详情", "加入选博主"
    }

    def is_province_line(line: str) -> bool:
        return any(p in line for p in provinces)

    def is_age_line(line: str) -> bool:
        if not line:
            return False

        line = line.strip()

        patterns = [
            r"0\s*-\s*3\s*岁?",
            r"3\s*-\s*6\s*岁?",
            r"6\s*-\s*12\s*岁?",
            r"12\s*岁?\+",
            r"12\+",
            r"12＋",
        ]

        return any(re.fullmatch(p, line) for p in patterns)

    def is_category_line(line: str) -> bool:
        return line in category_tags

    def is_possible_name(line: str) -> bool:
        if not line:
            return False

        if line in noise:
            return False

        if len(line) < 2 or len(line) > 32:
            return False

        if re.fullmatch(r"[0-9.,万千kK¥￥元/%\-\s]+", line):
            return False

        bad_contains = [
            "报价", "粉丝", "阅读", "互动", "合作表现", "合作报价",
            "筛选", "排序", "笔记", "日常", "操作", "匹配", "全部",
            "推荐", "指标", "剔除", "蒲公英", "品牌", "账号",
            "选择", "数据", "平台", "行业", "阶段", "添加合作", "发起邀约", "邀约", "加入", "查看"
        ]

        if any(w in line for w in bad_contains):
            return False

        return True

    def parse_price(block: str):
        patterns = [
            r"[¥￥]\s*([0-9]+(?:\.[0-9]+)?)",
            r"([0-9]+(?:\.[0-9]+)?)\s*元",
            r"报价[^0-9]{0,12}([0-9]+(?:\.[0-9]+)?)",
            r"图文[^0-9]{0,12}([0-9]+(?:\.[0-9]+)?)",
            r"视频[^0-9]{0,12}([0-9]+(?:\.[0-9]+)?)",
        ]

        for p in patterns:
            m = re.search(p, block)
            if m:
                try:
                    return int(float(m.group(1)))
                except Exception:
                    return None

        return None

    def parse_num(line: str):
        if not line:
            return None

        s = line.replace(",", "")

        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*万", s)
        if m:
            return int(float(m.group(1)) * 10000)

        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*千", s)
        if m:
            return int(float(m.group(1)) * 1000)

        m = re.search(r"([0-9]+)", s)
        if m:
            return int(m.group(1))

        return None

    cards = []
    seen = set()

    for i in range(len(lines) - 5):
        if len(cards) >= limit:
            break

        name = lines[i]

        if not is_possible_name(name):
            continue

        window = lines[i:i + 30]
        block = "\n".join(window)

        has_location = any(is_province_line(x) for x in lines[i + 1:i + 5])
        has_age = any(is_age_line(x) for x in lines[i + 1:i + 8])
        has_category = any(is_category_line(x) for x in lines[i + 1:i + 10])
        has_coop = "合作" in block or "期待与" in block

        if not (has_location and has_age and has_category):
            continue

        if name in seen:
            continue

        # 列表页容易把出生日期、年龄段误识别成报价，因此暂不在列表页解析报价。
        # 后续进入博主详情页或邀约页后再精确读取图文/视频报价。
        price = None

        # 列表页文本中的数字可能来自出生日期、年龄段等，先不强行解析。
        # 后续进入博主详情页后再精确采集粉丝、阅读、互动和报价。
        fans_count = None
        read_median = None
        interaction_median = None

        cards.append({
            "blogger_name": name,
            "raw_text": block,
            "profile_url": page.url,
            "graphic_price": price,
            "video_price": price,
            "fans_count": fans_count,
            "read_median": read_median,
            "interaction_median": interaction_median,
            "data_score": 10,
            "price_score": 10
        })

        seen.add(name)

    if not cards:
        print("未识别到真实博主，输出前180行页面文本供调试：")
        for idx, line in enumerate(lines[:180]):
            print(idx, line)

        for idx in range(limit):
            cards.append({
                "blogger_name": f"候选博主_{idx + 1}",
                "raw_text": body_text[:3000],
                "profile_url": page.url,
                "graphic_price": None,
                "video_price": None,
                "fans_count": None,
                "read_median": None,
                "interaction_median": None,
                "data_score": 10,
                "price_score": 10
            })

    print("真实/候选博主采集结果：")
    for c in cards[:limit]:
        print(
            f"- {c.get('blogger_name')} | "
            f"粉丝:{c.get('fans_count')} | "
            f"报价:{c.get('graphic_price')} | "
            f"阅读:{c.get('read_median')} | "
            f"互动:{c.get('interaction_median')} | "
            f"链接:{c.get('profile_url')}"
        )

    return cards[:limit]


def collect_recent_notes(page, limit: int, screenshot_dir: str, blogger_name: str):
    """
    采集博主详情页文本和截图。
    当前阶段先保存整页详情文本，后续再精细解析最近5篇笔记标题、报价、粉丝、阅读和互动数据。
    """
    Path(screenshot_dir).mkdir(parents=True, exist_ok=True)
    Path("data/detail_texts").mkdir(parents=True, exist_ok=True)

    page.bring_to_front()
    page.wait_for_timeout(5000)

    # 滚动详情页，触发更多内容加载
    for _ in range(6):
        page.mouse.wheel(0, 900)
        page.wait_for_timeout(1000)

    text = page.inner_text("body", timeout=20000)

    safe_name = (
        blogger_name
        .replace("/", "_")
        .replace(" ", "_")
        .replace("\\", "_")
        .replace(":", "_")
        .replace("*", "_")
        .replace("?", "_")
        .replace('"', "_")
        .replace("<", "_")
        .replace(">", "_")
        .replace("|", "_")
    )

    screenshot_path = str(Path(screenshot_dir) / f"{safe_name}_page.png")
    text_path = str(Path("data/detail_texts") / f"{safe_name}_detail.txt")

    page.screenshot(path=screenshot_path, full_page=True)

    with open(text_path, "w", encoding="utf-8") as f:
        f.write(text)

    print(f"已保存详情页文本：{text_path}")
    print(f"已保存详情页截图：{screenshot_path}")

    return {
        "notes_text": text,
        "screenshots": [screenshot_path],
        "text_path": text_path
    }


def fill_invite_form(page, blogger: dict, config: dict, submit: bool):
    body = page.inner_text("body", timeout=15000)

    danger_words = ["付款", "充值", "保证金", "授权扣费"]
    if any(w in body for w in danger_words):
        raise RuntimeError("页面出现付款/充值/保证金/授权扣费，停止操作")

    if submit:
        return "submitted_placeholder"
    else:
        return "filled_not_submitted_placeholder"


def open_blogger_detail(page, blogger: dict):
    """
    点击博主昵称进入详情页。
    兼容两种情况：
    1. 当前页跳转到详情页
    2. 新开 tab / popup
    """
    name = blogger.get("blogger_name")

    if not name:
        raise RuntimeError("缺少 blogger_name，无法进入详情页")

    page.bring_to_front()
    page.wait_for_timeout(1000)

    old_url = page.url
    old_pages = page.context.pages

    print(f"准备进入博主详情页：{name}")

    # 优先精确点击昵称文本
    try:
        with page.expect_popup(timeout=5000) as popup_info:
            page.get_by_text(name, exact=True).first.click(timeout=5000)
        detail_page = popup_info.value
        detail_page.wait_for_load_state("domcontentloaded", timeout=20000)
        detail_page.wait_for_timeout(5000)
        print(f"已打开新详情页：{detail_page.url}")
        return detail_page
    except Exception:
        pass

    # 如果没有 popup，则尝试当前页点击跳转
    try:
        page.get_by_text(name, exact=True).first.click(timeout=5000)
        page.wait_for_timeout(5000)

        if page.url != old_url:
            print(f"当前页已跳转详情页：{page.url}")
            return page
    except Exception:
        pass

    # 模糊点击
    try:
        page.locator(f"text={name}").first.click(timeout=5000)
        page.wait_for_timeout(5000)

        if page.url != old_url:
            print(f"当前页已跳转详情页：{page.url}")
            return page
    except Exception:
        pass

    print(f"未能点击进入 {name} 的详情页，将继续使用当前页面文本")
    return page


def return_to_list_page(detail_page, list_page):
    """
    采集详情后返回列表页。
    """
    try:
        if detail_page != list_page:
            detail_page.close()
            list_page.bring_to_front()
            list_page.wait_for_timeout(2000)
            return list_page

        # 同一个页面跳转时，尝试后退
        detail_page.go_back(timeout=15000)
        detail_page.wait_for_timeout(5000)
        return detail_page
    except Exception as e:
        print(f"返回列表页失败：{e}")
        return list_page


def extract_detail_metrics(detail_text: str):
    """
    从蒲公英博主详情页文本中提取：
    - 粉丝数
    - 图文报价
    - 视频报价
    - 阅读中位数
    - 互动中位数
    - 最近笔记标题
    """
    import re

    lines = [x.strip() for x in (detail_text or "").splitlines() if x.strip()]

    def parse_money(s: str):
        if not s:
            return None
        s = s.replace(",", "")
        m = re.search(r"[¥￥]\s*([0-9]+(?:\.[0-9]+)?)", s)
        if m:
            return int(float(m.group(1)))

        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*元", s)
        if m:
            return int(float(m.group(1)))

        return None

    def parse_number(s: str):
        if not s:
            return None

        s = s.replace(",", "")

        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*万", s)
        if m:
            return int(float(m.group(1)) * 10000)

        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*千", s)
        if m:
            return int(float(m.group(1)) * 1000)

        m = re.search(r"([0-9]+(?:\.[0-9]+)?)", s)
        if m:
            return int(float(m.group(1)))

        return None

    def next_number_after(label: str):
        for i, line in enumerate(lines):
            if line == label or label in line:
                for j in range(i + 1, min(i + 5, len(lines))):
                    val = parse_number(lines[j])
                    if val is not None:
                        return val
        return None

    def next_money_after(label: str):
        for i, line in enumerate(lines):
            if line == label or label in line:
                for j in range(i + 1, min(i + 5, len(lines))):
                    val = parse_money(lines[j])
                    if val is not None:
                        return val
        return None

    fans_count = next_number_after("粉丝数")
    graphic_price = next_money_after("图文笔记一口价")
    video_price = next_money_after("视频笔记一口价")
    read_median = next_number_after("阅读中位数")
    interaction_median = next_number_after("互动中位数")

    # 提取近期笔记标题：通常在"笔记案例"后面，且标题后面跟"阅读"
    note_titles = []
    for i, line in enumerate(lines):
        if line == "阅读" and i >= 1:
            title = lines[i - 1]

            bad_words = {
                "日常笔记", "合作笔记", "图文笔记", "视频笔记",
                "全部流量", "全部类型", "最新发布", "含推广流量"
            }

            if title not in bad_words and len(title) >= 4:
                note_titles.append(title)

    # 去重并保留前5条
    dedup_titles = []
    for title in note_titles:
        if title not in dedup_titles:
            dedup_titles.append(title)

    recent_note_titles = dedup_titles[:5]

    metrics = {
        "fans_count": fans_count,
        "graphic_price": graphic_price,
        "video_price": video_price,
        "read_median": read_median,
        "interaction_median": interaction_median,
        "recent_note_titles": recent_note_titles,
    }

    print("详情页指标提取结果：")
    print(f"- 粉丝数：{fans_count}")
    print(f"- 图文报价：{graphic_price}")
    print(f"- 视频报价：{video_price}")
    print(f"- 阅读中位数：{read_median}")
    print(f"- 互动中位数：{interaction_median}")
    print(f"- 近期笔记标题：{recent_note_titles}")

    return metrics

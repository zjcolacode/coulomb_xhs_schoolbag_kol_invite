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


def collect_blogger_cards(page, limit: int, config: dict = None, exclude_names: set = None):
    """
    蒲公英真实博主强解析版。

    参数（后两个均向后兼容，老调用位不传也能跑）：
    - config: 全局配置，用于读取 filter.negative_name_keywords 等策略
    - exclude_names: 外部传入的需跳过的博主名集合（一般从 candidates.csv 历史组装）

    当前蒲公英页面文本结构类似：
    昊宝2016.9.03
    浙江 温州市
    6-12
    萌娃
    母婴
    期待与「服装配饰」行业合作
    """

    # P1：从 config 读负向关键词
    negative_keywords = list(
        ((config or {}).get("filter", {}) or {}).get("negative_name_keywords", []) or []
    )
    exclude_names = set(exclude_names or set())

    if negative_keywords:
        print(f"启用负向名字黑名单：{negative_keywords}")
    if exclude_names:
        print(f"启用历史去重：跳过 {len(exclude_names)} 个已采集过的博主")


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

        # 分类标签不是博主名（如“母婴”“萌娃”“亲子”，避免 DOM 兑底解析时误入）
        if line in category_tags:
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

    def is_pure_number_line(line: str) -> bool:
        """是否为可解析为数字的行（含 1.9w / 7233 / 14,275 等）。
        要排除：年龄段（6-12岁、3-6岁）、出生日期（2016.9.03）、子女标签（2+、3+）。
        """
        if not line or line in ("--", "-"):
            return False

        s = line.strip()

        # 子女标签：2+、3+、12+、12＋
        if re.fullmatch(r"\d{1,2}[+＋]", s):
            return False

        # 年龄段：0-3、3-6、6-12、6-12岁
        if re.fullmatch(r"\d{1,2}\s*-\s*\d{1,2}\s*岁?", s):
            return False

        # 出生日期：2016.9.03、2015.12.5
        if re.fullmatch(r"\d{4}\.\d{1,2}(?:\.\d{1,2})?", s):
            return False

        # 纯数字（可含逗号/小数点/万/千/k）
        if re.fullmatch(r"[¥￥]?\s*[\d,]+(?:\.\d+)?\s*[万千wWkK]?", s):
            return True

        return False

    def parse_metric_number(line: str):
        if not line:
            return None
        s = line.replace(",", "").strip()

        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*[万w]", s, re.IGNORECASE)
        if m:
            return int(float(m.group(1)) * 10000)

        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*[千k]", s, re.IGNORECASE)
        if m:
            return int(float(m.group(1)) * 1000)

        m = re.search(r"([0-9]+(?:\.[0-9]+)?)", s)
        if m:
            return int(float(m.group(1)))

        return None

    cards = []
    seen = set()
    skipped_negative = 0
    skipped_history = 0

    def _pass_lines_to_cards(lines):
        """对一组 lines 执行一遍候选解析，命中即追加到外层 cards/seen/skipped_*。

        设计为可重入：滚动加载更多博主后再次调用即可，已 seen 的名字不会重复处理。
        为避免多轮滚动重复计数，被负向/历史过滤的名字也会加入 seen。
        """
        nonlocal skipped_negative, skipped_history
        for i in range(len(lines) - 5):
            if len(cards) >= limit:
                return

            name = lines[i]

            if not is_possible_name(name):
                continue

            # P1：负向名字黑名单（名字含“备孕”等 → 不可能是亲子博主）
            if negative_keywords and any(kw in name for kw in negative_keywords):
                if name not in seen:
                    skipped_negative += 1
                    seen.add(name)
                continue

            # P1：历史去重（candidates.csv 中已采集过的名字不再进人）
            if name in exclude_names:
                if name not in seen:
                    skipped_history += 1
                    seen.add(name)
                continue

            window = lines[i:i + 40]
            block = "\n".join(window)

            has_location = any(is_province_line(x) for x in lines[i + 1:i + 5])
            has_age = any(is_age_line(x) for x in lines[i + 1:i + 8])
            has_category = any(is_category_line(x) for x in lines[i + 1:i + 10])
            has_coop = "合作" in block or "期待与" in block

            if not (has_location and has_age and has_category):
                continue

            if name in seen:
                continue

            # 从列表页窗口直接解析数据。
            # 定位 anchor：「近期有...笔记」行 或 「母婴亲子...」行，之后依次出现 fans/read/interaction/price。
            anchor_idx = None
            for k, w_line in enumerate(window):
                if "近期有" in w_line and "笔记" in w_line:
                    anchor_idx = k
                    break
            if anchor_idx is None:
                for k, w_line in enumerate(window):
                    if w_line.startswith("母婴亲子") or w_line == "合作":
                        anchor_idx = k

            fans_count = None
            read_median = None
            interaction_median = None
            price = None

            if anchor_idx is not None:
                # anchor 之后收集数字序列
                metric_lines = []
                for w_line in window[anchor_idx + 1:anchor_idx + 20]:
                    # 遇到 ¥ 符号则停止收集数据指标，进入报价区
                    if w_line in ("¥", "￥"):
                        break
                    if w_line in ("--", "-"):
                        metric_lines.append(None)
                    elif is_pure_number_line(w_line):
                        metric_lines.append(parse_metric_number(w_line))

                # 前三个数字依次为 fans/read/interaction
                if len(metric_lines) >= 1:
                    fans_count = metric_lines[0]
                if len(metric_lines) >= 2:
                    read_median = metric_lines[1]
                if len(metric_lines) >= 3:
                    interaction_median = metric_lines[2]

                # 报价：找 ¥ 后第一个数字行
                for k in range(anchor_idx + 1, min(len(window), anchor_idx + 25)):
                    if window[k] in ("¥", "￥"):
                        for kk in range(k + 1, min(len(window), k + 4)):
                            if is_pure_number_line(window[kk]):
                                price = parse_metric_number(window[kk])
                                break
                        break

            # 质量兑底：真实博主必须至少有 fans 或 price 之一。
            # 防止 DOM 兑底解析时误取【“健康养生”/“亲子体验”等】分类标签/栏目名作为博主。
            if fans_count is None and price is None:
                continue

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

    # 第 1 遍：解析当前首屏 body_text
    _pass_lines_to_cards(lines)

    # P1+：候选不足 limit 时，从 DOM 中拿全部 .kol-info_detail 的 innerText 重新解析。
    # 原因：蒲公英博主列表 DOM 里 40 个 row 都在了（非虚拟滚动），inner_text("body") 受布局限制只返回可见部分文本；
    # 直接拿 .kol-info_detail 的 innerText 能拿到所有 row 的完整文本。
    if len(cards) < limit:
        try:
            dom_card_texts = page.eval_on_selector_all(
                ".kol-info_detail",
                """els => els.map(el => (el.innerText || el.textContent || '').trim())"""
            )
            if dom_card_texts:
                combined_text = "\n".join(dom_card_texts)
                extra_lines = [x.strip() for x in combined_text.splitlines() if x.strip()]
                print(f"采集不足 limit ({len(cards)}/{limit})，从 DOM 拿 {len(dom_card_texts)} 个 .kol-info_detail 兑底解析（共 {len(extra_lines)} 行文本）...")
                prev_count = len(cards)
                _pass_lines_to_cards(extra_lines)
                if len(cards) > prev_count:
                    print(f"DOM 兑底解析补全：{prev_count} → {len(cards)}")
                else:
                    print(f"DOM 兑底解析未采到新博主（可能本次搜索结果合格博主总数 = {len(cards)}）")
        except Exception as e:
            print(f"DOM 兑底解析失败（不影响已采集结果）：{e}")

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

    # P1：输出过滤统计
    if skipped_negative or skipped_history:
        print(
            f"采集阶段过滤统计：负向黑名单跳过 {skipped_negative} 个，"
            f"历史去重跳过 {skipped_history} 个"
        )

    # ============================================================
    # 增强：用 DOM 选择器取表格中每个博主行的索引和名字
    # 这里不靠纯文本解析，而是拿蒲公英表格里 .kol-info_detail 的顺序，
    # 后续 open_blogger_detail 会用这个索引精准点击该行的昵称，
    # 避免 page.get_by_text(name) 被导航/提示包/同名元素误匹配。
    # ============================================================
    try:
        dom_blogger_names = page.eval_on_selector_all(
            ".kol-info_detail",
            """els => els.map(el => {
                const sp = el.querySelector('.d-text, span');
                return sp ? (sp.innerText || sp.textContent || '').trim() : '';
            })"""
        )
        print(f"DOM 中识别到 {len(dom_blogger_names)} 个博主行")

        # 双向匹配：blogger_name vs DOM 名，允许子串包含（处理名字带括号后缀、空格不一致等场景）
        used_indices = set()
        for c in cards:
            cn = (c.get("blogger_name") or "").strip()
            if not cn:
                continue
            for i, dom_name in enumerate(dom_blogger_names):
                if i in used_indices:
                    continue
                if not dom_name:
                    continue
                if dom_name == cn or cn in dom_name or dom_name in cn:
                    c["card_index"] = i
                    c["dom_blogger_name"] = dom_name  # 保留页面上看到的完整名字，点击时用
                    used_indices.add(i)
                    break

        with_idx = sum(1 for c in cards[:limit] if "card_index" in c)
        print(f"已关联 card_index：{with_idx}/{min(len(cards), limit)}")
    except Exception as e:
        print(f"DOM 取博主索引失败（不影响主流程，仅点击优先路径会退化）：{e}")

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


def safety_check(page):
    """
    安全检查：检测页面中是否出现真正会产生扣费的弹窗、验证码或登录失效。
    注意：资原台页面边角自带「去充值/账号余额/我的账户」入口，不是邀约阶段的风险，故不作为检查项。
    只检测需要用户主动确认付款/授权的明确危险词。
    如果发现异常，抛出 RuntimeError 终止操作。
    """
    body = page.inner_text("body", timeout=15000)

    # 仅检测需要用户确认付款的明确提示（避免误伤页面自带「去充值」按钮）
    danger_phrases = [
        "确认付款", "立即付款", "确认支付", "立即支付",
        "授权扣费", "授权扣款", "同意扣费", "开通扣费",
        "冻结保证金", "扣除保证金", "支付保证金",
        "输入支付密码", "请输入金额",
    ]
    hit = [w for w in danger_phrases if w in body]
    if hit:
        raise RuntimeError(f"页面出现付款/授权扣费危险词：{hit}，停止操作")

    captcha_words = ["请完成验证", "滑动验证", "图形验证", "拖动滑块"]
    if any(w in body for w in captcha_words):
        raise RuntimeError("页面出现验证码，停止操作")

    logout_words = ["登录已失效", "请重新登录", "扫码登录"]
    if any(w in body for w in logout_words):
        raise RuntimeError("登录已失效，停止操作")

    return True


def click_invite_button(page):
    """
    在博主详情页点击「发起邀约」按钮。
    """
    selectors = [
        "button:has-text('发起邀约')",
        "a:has-text('发起邀约')",
        "div:has-text('发起邀约')",
        "text=发起邀约",
    ]

    for selector in selectors:
        try:
            el = page.locator(selector).first
            if el.is_visible(timeout=3000):
                el.click(timeout=5000)
                page.wait_for_timeout(3000)
                print("已点击「发起邀约」按钮")
                return True
        except Exception:
            pass

    raise RuntimeError("未找到「发起邀约」按钮")


def wait_for_invite_form(page):
    """
    等待邀约表单弹窗加载完成。
    """
    form_indicators = [
        "textarea",
        "input[placeholder*='邀约']",
        "input[placeholder*='留言']",
        "textarea[placeholder*='留言']",
        "div.modal",
        "div.dialog",
    ]

    for indicator in form_indicators:
        try:
            page.locator(indicator).first.wait_for(state="visible", timeout=8000)
            print(f"邀约表单已加载（匹配: {indicator}）")
            return True
        except Exception:
            pass

    # 最后检查页面文本是否包含邀约表单相关内容
    body = page.inner_text("body", timeout=10000)
    if "邀约" in body and ("留言" in body or "话术" in body or "发送" in body or "提交" in body):
        print("邀约表单已加载（通过文本匹配确认）")
        return True

    raise RuntimeError("邀约表单未能加载")


def check_invite_result(page):
    """
    检查邀约提交结果：成功 / 失败 / 重复。
    """
    page.wait_for_timeout(3000)
    body = page.inner_text("body", timeout=10000)

    success_words = ["邀约成功", "发送成功", "已发送", "邀约已发送"]
    if any(w in body for w in success_words):
        return "submitted"

    duplicate_words = ["已邀约", "重复邀约", "已经邀约过"]
    if any(w in body for w in duplicate_words):
        return "duplicate"

    fail_words = ["邀约失败", "发送失败", "操作失败", "系统繁忙"]
    if any(w in body for w in fail_words):
        return "failed"

    # 如果没有明确提示，认为可能成功（表单关闭通常意味着成功）
    return "submitted_unconfirmed"


def fill_invite_form(page, blogger: dict, config: dict, submit: bool):
    """
    在博主详情页点击发起邀约，填写话术，提交。
    返回状态：submitted / failed / blocked / dry_run / duplicate
    """
    # 1. 安全检查
    safety_check(page)

    # 2. 点击「发起邀约」按钮
    click_invite_button(page)

    # 3. 等待邀约弹窗/表单出现
    wait_for_invite_form(page)

    # 4. 再次安全检查（表单打开后）
    safety_check(page)

    # 5. 定位话术输入框并填入邀约话术
    message = config["invite"]["message"]

    textarea_selectors = [
        "textarea[placeholder*='留言']",
        "textarea[placeholder*='邀约']",
        "textarea[placeholder*='请输入']",
        "textarea",
    ]

    filled = False
    for selector in textarea_selectors:
        try:
            textarea = page.locator(selector).first
            if textarea.is_visible(timeout=3000):
                textarea.click(timeout=3000)
                textarea.fill(message)
                print(f"已填入邀约话术：{message[:30]}...")
                filled = True
                break
        except Exception:
            pass

    if not filled:
        # 尝试 input 输入框
        input_selectors = [
            "input[placeholder*='留言']",
            "input[placeholder*='邀约']",
            "input[placeholder*='请输入']",
        ]
        for selector in input_selectors:
            try:
                input_el = page.locator(selector).first
                if input_el.is_visible(timeout=3000):
                    input_el.click(timeout=3000)
                    input_el.fill(message)
                    print(f"已填入邀约话术（input）：{message[:30]}...")
                    filled = True
                    break
            except Exception:
                pass

    if not filled:
        print("警告：未找到话术输入框，尝试直接提交")

    # 6. 如果 submit=True，点击提交按钮
    if not submit:
        print("dry_run 模式：不实际提交")
        # 关闭弹窗
        try:
            page.keyboard.press("Escape")
            page.wait_for_timeout(1000)
        except Exception:
            pass
        return "dry_run"

    submit_selectors = [
        "button:has-text('确认')",
        "button:has-text('提交')",
        "button:has-text('发送')",
        "button:has-text('确定')",
        "button[type='submit']",
    ]

    submitted = False
    for selector in submit_selectors:
        try:
            btn = page.locator(selector).first
            if btn.is_visible(timeout=3000):
                btn.click(timeout=5000)
                print(f"已点击提交按钮（{selector}）")
                submitted = True
                break
        except Exception:
            pass

    if not submitted:
        print("未找到提交按钮，邀约失败")
        return "failed"

    # 7. 检查提交结果
    result = check_invite_result(page)
    print(f"邀约结果：{result}")
    return result


def click_invite_in_list(page, blogger_name: str, pgy_home_url: str, config: dict = None):
    """
    在资原台「找博主」列表页中定位博主，并在该博主卡片内点击「发起邀约」按钮。

    策略：
    1. 进入「找博主」列表页。
    2. 使用类目关键词进行筛选（同筛选阶段），确保目标博主出现在列表中。
    3. 滚动加载，用 JS evaluate 定位「同时含博主名 + 「发起邀约」 + 「添加合作」」的最小祖先（即该博主的卡片）。
    4. 在该卡片内找到「发起邀约」按钮点击。
    """
    page.bring_to_front()

    # 清除可能存在的旧 Modal 遮罩（上次调用未正常退出可能留下 d-modal-mask）
    try:
        # 按 ESC 关闭任何可能打开的 Modal
        for _ in range(3):
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)
        # 检查是否仍有 mask
        has_mask = page.evaluate("() => !!document.querySelector('.d-modal-mask')")
        if has_mask:
            print("检测到残留 d-modal-mask，刷新页面重置状态")
            page.reload(wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(5000)
    except Exception:
        pass

    # 确保在资原台页面
    if "pgy.xiaohongshu.com" not in page.url:
        page.goto(pgy_home_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(5000)

    # 进入找博主列表页
    try:
        go_to_find_blogger(page)
    except Exception:
        pass

    # 用同一套类目关键词筛选，确保博主出现在结果中
    if config is not None:
        try:
            apply_filters(page, config)
        except Exception:
            pass

    # 滚动加载更多列表
    for _ in range(10):
        page.mouse.wheel(0, 1200)
        page.wait_for_timeout(500)

    # 用 JS evaluate 定位博主卡片（同时含博主名 + 「发起邀约」 + 「添加合作」）
    # 返回卡片在页面中的序号，以及卡片内「发起邀约」按钮的唯一 data-* 标记，供后续 Playwright 点击
    locate_result = page.evaluate(
        """
        (name) => {
            const allEls = document.querySelectorAll('*');
            // 1. 查找最小的同时包含博主名、「发起邀约」、「添加合作」的元素（即卡片本身）
            let card = null;
            let minSize = Infinity;
            for (const el of allEls) {
                const txt = el.textContent || '';
                if (txt.includes(name) && txt.includes('发起邀约') && txt.includes('添加合作')) {
                    if (txt.length < minSize) {
                        minSize = txt.length;
                        card = el;
                    }
                }
            }
            if (!card) return {ok: false, reason: 'no_card'};

            // 2. 在卡片内查找「发起邀约」按钮
            //    资原台实际渲染：A.operate-btn d-link --color-muted（不是 BUTTON）
            //    优先选择：operate-btn class > BUTTON > d-button > A > 其他
            //    文本 trim 后须为 '发起邀约'。
            const candidates = [];
            const innerEls = card.querySelectorAll('*');
            for (const el of innerEls) {
                const txt = (el.textContent || '').trim();
                if (txt !== '发起邀约') continue;
                const cls = (el.className || '').toString();
                const tag = el.tagName;
                // 仅排除明确的 disabled
                if (cls.includes('disabled') || cls.includes('--disabled')) continue;
                // 优先级（数字越小越优）
                let priority = 99;
                if (cls.includes('operate-btn')) priority = 1;          // 蒲公英实际使用的按钮 class
                else if (tag === 'BUTTON') priority = 2;
                else if (cls.includes('d-button')) priority = 3;
                else if (tag === 'A' || cls.includes('d-link')) priority = 4;
                else priority = 9;
                candidates.push({el, priority, tag, cls});
            }
            candidates.sort((a, b) => a.priority - b.priority);
            if (candidates.length === 0) {
                return {ok: false, reason: 'no_invite_button_in_card', cardText: (card.textContent || '').slice(0, 200)};
            }
            const target = candidates[0].el;
            // 3. 为该按钮打上临时标记，供 Playwright 定位
            target.setAttribute('data-coulomb-invite-target', '1');
            target.scrollIntoView({behavior: 'instant', block: 'center'});
            return {ok: true, tag: target.tagName, cls: (target.className||'').toString().slice(0, 100), priority: candidates[0].priority};
        }
        """,
        blogger_name,
    )

    if not locate_result or not locate_result.get("ok"):
        raise RuntimeError(
            f"未能在列表页定位 {blogger_name} 的「发起邀约」按钮（{locate_result}）"
        )

    print(
        f"已定位 {blogger_name} 的「发起邀约」按钮【{locate_result.get('tag')}.{locate_result.get('cls', '')[:30]}, priority={locate_result.get('priority')}】"
    )

    page.wait_for_timeout(500)

    # 用 Playwright 真实 click（带真实事件 mouseover/mousedown/mouseup）
    try:
        page.locator("[data-coulomb-invite-target='1']").first.click(timeout=5000)
        print("已在列表页点击「发起邀约」按钮（Playwright real click）")
    except Exception as e:
        # 回退：JS click
        print(f"Playwright click 失败 {e}，回退 JS click")
        page.evaluate("""() => { const el = document.querySelector("[data-coulomb-invite-target='1']"); if (el) el.click(); }""")

    page.wait_for_timeout(3000)
    return page


def _select_cooperation_in_modal(page, intent: str, mode: str, way: str):
    """
    在「合作诉求」Modal 中选择三组单选：
      - 合作诉求：笔记合作 / 直播合作
      - 合作模式：定制合作 / 种收联动
      - 建联方式：线上邀约
    Modal 在 page 上以 .d-modal 节点形式存在。
    返回选中的选项数量。
    """
    # 使用 JS 在 .d-modal 内定位包含指定文本的选项并点击
    options = [opt for opt in [intent, mode, way] if opt]
    selected_count = 0
    for label in options:
        try:
            result = page.evaluate(
                """
                (label) => {
                    const modal = document.querySelector('.d-modal');
                    if (!modal) return {ok: false, reason: 'no_modal'};
                    // 在 modal 内查找 textContent.trim() == label 的最小元素
                    const all = modal.querySelectorAll('*');
                    let target = null;
                    let minLen = Infinity;
                    for (const el of all) {
                        const txt = (el.textContent || '').trim();
                        if (txt !== label) continue;
                        if (txt.length < minLen) { minLen = txt.length; target = el; }
                    }
                    if (!target) return {ok: false, reason: 'no_option', label: label};
                    target.setAttribute('data-coulomb-modal-opt', '1');
                    target.scrollIntoView({behavior: 'instant', block: 'center'});
                    return {ok: true, tag: target.tagName, cls: (target.className||'').toString().slice(0, 80)};
                }
                """,
                label,
            )
            if not result or not result.get("ok"):
                print(f"  未在 Modal 中找到选项「{label}」：{result}")
                continue
            # Playwright 真实点击
            page.locator("[data-coulomb-modal-opt='1']").first.click(timeout=3000, force=True)
            # 清除临时标记供下一个选项使用
            page.evaluate("() => { const el = document.querySelector(\"[data-coulomb-modal-opt='1']\"); if (el) el.removeAttribute('data-coulomb-modal-opt'); }")
            selected_count += 1
            print(f"  已选择「{label}」 【{result.get('tag')}.{result.get('cls', '')[:30]}】")
            page.wait_for_timeout(300)
        except Exception as e:
            print(f"  选择「{label}」异常：{e}")
            continue
    return selected_count


def _modal_confirm(page):
    """
    在合作诉求 Modal 底部点击「发起邀约」提交按钮，触发跳转到完整邀约表单页。
    注意：Modal 底部「发起邀约」按钮 与 顶部标题「发起邀约」同名，需要用 last 或 限定可点击。
    """
    # 用 JS 在 .d-modal 内查找底部提交按钮（button 标签 或 含 primary class 的可点击元素）
    result = page.evaluate(
        """
        () => {
            const modal = document.querySelector('.d-modal');
            if (!modal) return {ok: false, reason: 'no_modal'};
            // 优先：button.--type-primary / button.d-button-primary，文本含'发起邀约'或'下一步'或'确定'
            const all = modal.querySelectorAll('button, a, div');
            const candidates = [];
            for (const el of all) {
                const txt = (el.textContent || '').trim();
                if (!['发起邀约', '下一步', '确认', '确定'].includes(txt)) continue;
                const cls = (el.className || '').toString();
                if (cls.includes('disabled')) continue;
                let p = 99;
                if (el.tagName === 'BUTTON' && cls.includes('primary')) p = 1;
                else if (el.tagName === 'BUTTON') p = 2;
                else if (cls.includes('d-button')) p = 3;
                else p = 5;
                candidates.push({el, p, txt, tag: el.tagName, cls: cls.slice(0, 60)});
            }
            candidates.sort((a, b) => a.p - b.p);
            if (candidates.length === 0) return {ok: false, reason: 'no_submit_btn'};
            const target = candidates[0].el;
            target.setAttribute('data-coulomb-modal-submit', '1');
            return {ok: true, txt: candidates[0].txt, tag: candidates[0].tag, cls: candidates[0].cls};
        }
        """
    )
    if not result or not result.get("ok"):
        print(f"  Modal 提交按钮未找到：{result}")
        return False
    try:
        page.locator("[data-coulomb-modal-submit='1']").first.click(timeout=3000, force=True)
        print(f"  已点击 Modal 提交按钮「{result.get('txt')}」 【{result.get('tag')}.{result.get('cls')}】")
        return True
    except Exception as e:
        print(f"  点击 Modal 提交按钮失败：{e}")
        return False


def _wait_for_invite_form_page(context, page, timeout_ms: int = 15000):
    """
    等待邀约表单页（URL 含 /invite-form）出现。
    优先在已有 context 的页面中查找；若无，则等当前 page 跳转。
    返回表单页 page 对象。
    """
    import time as _t
    deadline = _t.time() + timeout_ms / 1000.0

    while _t.time() < deadline:
        # 在 context 所有页面中找 invite-form
        for p in context.pages:
            try:
                if "invite-form" in (p.url or ""):
                    p.bring_to_front()
                    try:
                        p.wait_for_load_state("domcontentloaded", timeout=5000)
                    except Exception:
                        pass
                    return p
            except Exception:
                continue

        # 当前 page 自身可能也已跳转
        try:
            if "invite-form" in (page.url or ""):
                return page
        except Exception:
            pass

        page.wait_for_timeout(500)

    raise RuntimeError("邀约表单页（/invite-form）未在超时内打开")


def _form_fill_product_name(form_page, product_name: str):
    """填写「产品名称」输入框（限 20 字符）。"""
    name = (product_name or "")[:20]
    selectors = [
        "input[placeholder*='产品名称']",
        "input[placeholder='请输入产品名称']",
    ]
    for sel in selectors:
        try:
            box = form_page.locator(sel).first
            if box.is_visible(timeout=2000):
                box.click(timeout=2000)
                box.fill("")
                box.fill(name)
                print(f"已填入产品名称：{name}")
                return True
        except Exception:
            continue
    return False


def _form_fill_content(form_page, content: str):
    """填写「合作内容介绍」textarea。"""
    selectors = [
        "textarea[placeholder*='合作']",
        "textarea[placeholder*='内容']",
        "textarea[placeholder*='介绍']",
        "textarea[placeholder*='请输入']",
        "textarea",
    ]
    for sel in selectors:
        try:
            ta = form_page.locator(sel).first
            if ta.is_visible(timeout=2000):
                ta.click(timeout=2000)
                ta.fill("")
                ta.fill(content)
                print(f"已填入合作内容介绍（{len(content)} 字）")
                return True
        except Exception:
            continue
    return False


def _form_fill_publish_date(form_page, start_offset_days: int, end_offset_days: int):
    """
    填写「期望发布时间」起止日期。蒲公英用 d-date-picker，input 通常 readonly，
    所以用 JS 直接设置值 + 触发 input 事件。
    """
    from datetime import date, timedelta
    today = date.today()
    start = (today + timedelta(days=start_offset_days)).strftime("%Y-%m-%d")
    end = (today + timedelta(days=end_offset_days)).strftime("%Y-%m-%d")

    # 方案 A：直接 fill placeholder 为「开始日期」「结束日期」的 input
    pairs = [("开始日期", start), ("结束日期", end)]
    success = 0
    for placeholder, value in pairs:
        sel = f"input[placeholder='{placeholder}']"
        try:
            box = form_page.locator(sel).first
            if box.is_visible(timeout=2000):
                # 部分日期组件 input readonly，需要先点开 picker 再回退 JS 赋值
                try:
                    box.click(timeout=2000)
                    form_page.wait_for_timeout(300)
                    box.fill(value)
                    form_page.keyboard.press("Enter")
                    form_page.wait_for_timeout(300)
                    success += 1
                    print(f"已填入{placeholder}：{value}")
                    continue
                except Exception:
                    pass

                # 回退：用 JS 设值
                try:
                    form_page.evaluate(
                        """
                        ({sel, val}) => {
                            const el = document.querySelector(sel);
                            if (!el) return false;
                            const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
                            setter.call(el, val);
                            el.dispatchEvent(new Event('input', {bubbles: true}));
                            el.dispatchEvent(new Event('change', {bubbles: true}));
                            el.dispatchEvent(new Event('blur', {bubbles: true}));
                            return true;
                        }
                        """,
                        {"sel": sel, "val": value},
                    )
                    success += 1
                    print(f"已通过 JS 设入{placeholder}：{value}")
                except Exception as e:
                    print(f"设入{placeholder}失败：{e}")
        except Exception:
            pass

    return success == 2


def _form_select_cooperation_type(form_page, cooperation_type: str):
    """
    在邀约表单页再次选择/确认合作类型单选项（如果页面有此控件）。
    """
    label_map = {
        "graphic": ["图文笔记一口价", "图文笔记"],
        "video": ["视频笔记一口价", "视频笔记"],
    }
    for label in label_map.get(cooperation_type, []):
        try:
            opt = form_page.locator(f"text={label}").first
            if opt.is_visible(timeout=1500):
                opt.click(timeout=2000)
                print(f"表单页已选择合作类型：{label}")
                return True
        except Exception:
            continue
    return False


def _form_submit(form_page):
    """在邀约表单页底部点击「发起邀约」提交按钮。"""
    submit_selectors = [
        "button:has-text('发起邀约')",
        "button:has-text('立即邀约')",
        "button:has-text('提交')",
        "button:has-text('确认提交')",
        "button[type='submit']",
    ]
    # 优先选择「页面右下/底部」可见且非 disabled 的按钮
    for sel in submit_selectors:
        try:
            btn = form_page.locator(sel).last  # 用 last，避免命中页面顶部「向 XXX 发起合作邀约」标题区按钮
            if btn.is_visible(timeout=2000):
                btn.scroll_into_view_if_needed(timeout=2000)
                btn.click(timeout=5000)
                print(f"已点击表单提交按钮（{sel}）")
                return True
        except Exception:
            continue
    return False


def submit_invite_form(page, config: dict, submit: bool):
    """
    完整的邀约提交流程（3 步）：
      Step 1: 列表页点击「发起邀约」后弹出的「合作诉求 Modal」中选择合作类型 → 触发跳转
      Step 2: 等待跳转到 /solar/pre-trade/invite-form 表单页（一般是新 tab）
      Step 3: 在表单页填写产品名称 / 合作内容介绍 / 期望发布时间 → 提交

    返回状态：submitted / submitted_unconfirmed / failed / duplicate / dry_run
    """
    invite_cfg = config.get("invite", {}) or {}
    brand_cfg = config.get("brand", {}) or {}
    cooperation_type = invite_cfg.get("cooperation_type", "graphic")
    intent = invite_cfg.get("cooperation_intent", "笔记合作")
    mode = invite_cfg.get("cooperation_mode", "定制合作")
    way = invite_cfg.get("connection_way", "线上邀约")
    product_name = invite_cfg.get("product_name") or brand_cfg.get("product_name") or ""
    content = invite_cfg.get("content_description") or invite_cfg.get("message", "")
    start_off = int(invite_cfg.get("publish_start_offset_days", 7))
    end_off = int(invite_cfg.get("publish_end_offset_days", 21))

    context = page.context

    # ============ Step 1: 处理「合作诉求选择」Modal ============
    print("等待合作诉求 Modal 出现...")
    page.wait_for_timeout(2000)

    # 安全检查（Modal 出现后页面态可能变化）
    safety_check(page)

    # 选择三组单选（合作诉求 / 合作模式 / 建联方式）
    selected = _select_cooperation_in_modal(page, intent, mode, way)
    if selected == 0:
        # 若 Modal 未捕获，可能页面已直接跳转，跳过本步
        print("未检测到合作诉求 Modal 选项，尝试直接进入表单页")
    else:
        print(f"已完成 Modal 选项（{selected}/3），点击提交按钮")
        # 选完后点「发起邀约」/「下一步」触发跳转
        _modal_confirm(page)

    # ============ Step 2: 等待跳转到 invite-form 表单页 ============
    try:
        form_page = _wait_for_invite_form_page(context, page, timeout_ms=15000)
    except RuntimeError as e:
        raise RuntimeError(f"邀约表单页未打开：{e}")

    print(f"已进入邀约表单页：{form_page.url}")
    form_page.wait_for_timeout(2000)

    # 表单页再次安全检查（防止误进入付款页等）
    safety_check(form_page)

    # ============ Step 3: 填写表单 ============
    # 表单页有的会再要求选合作类型（如果已经在 Modal 选过且自动带过来，重复点击是幂等的）
    _form_select_cooperation_type(form_page, cooperation_type)

    _form_fill_product_name(form_page, product_name)
    _form_fill_content(form_page, content)
    _form_fill_publish_date(form_page, start_off, end_off)

    # ============ Step 4: 提交 ============
    is_separate_form_page = form_page is not page

    if not submit:
        print("dry_run 模式：表单已填写完毕，不点击提交按钮")
        # dry_run 下也关闭表单 tab，避免多次调用后累积一堆邀约页
        if is_separate_form_page:
            try:
                form_page.close()
                page.bring_to_front()
            except Exception:
                pass
        return "dry_run"

    if not _form_submit(form_page):
        if is_separate_form_page:
            try:
                form_page.close()
                page.bring_to_front()
            except Exception:
                pass
        return "failed"

    # 等待结果
    form_page.wait_for_timeout(3000)
    try:
        result = check_invite_result(form_page)
    except Exception:
        result = "submitted_unconfirmed"
    print(f"邀约结果：{result}")

    # 提交后关闭表单 tab，回到列表页准备下一个邀约
    if is_separate_form_page:
        try:
            form_page.close()
            page.bring_to_front()
        except Exception:
            pass

    return result


def navigate_to_blogger_for_invite(page, context, blogger: dict, pgy_home_url: str):
    """
    从蒲公英后台导航到指定博主详情页，为发起邀约做准备。
    优先使用 profile_url 直接导航（必须是 blogger-detail 类型的 URL），
    如果无效则回退到搜索博主昵称。
    返回博主详情页的 page 对象。
    """
    blogger_name = blogger.get("blogger_name", "")
    profile_url = str(blogger.get("profile_url", "") or "")

    # 优先通过 profile_url 导航（必须是详情页 URL，含 blogger-detail）
    if profile_url and "blogger-detail" in profile_url:
        try:
            detail_page = context.new_page()
            detail_page.goto(profile_url, wait_until="domcontentloaded", timeout=30000)
            detail_page.wait_for_timeout(5000)

            # 验证：URL 未被跳转到登录页，且页面含合作/邀约相关入口
            current_url = detail_page.url
            body = detail_page.inner_text("body", timeout=10000)

            if "blogger-detail" in current_url and (
                "发起邀约" in body or "添加合作" in body or blogger_name in body
            ):
                print(f"已通过 URL 进入博主详情页：{blogger_name}")
                return detail_page
            else:
                print("URL 页面未通过验证，尝试搜索方式")
                detail_page.close()
        except Exception as e:
            print(f"通过 URL 导航失败：{e}")
            try:
                detail_page.close()
            except Exception:
                pass
    elif profile_url:
        print(f"profile_url 不是详情页格式，跳过 URL 路径：{profile_url[:80]}")

    # 搜索方式：进入找博主页面搜索昵称
    page.bring_to_front()

    # 确保在蒲公英首页或列表页
    if "pgy.xiaohongshu.com" not in page.url:
        page.goto(pgy_home_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(5000)

    # 点击「找博主」确保进入列表页
    try:
        go_to_find_blogger(page)
    except Exception:
        pass

    # 搜索博主昵称
    search_selectors = [
        "input[placeholder*='搜昵称']",
        "input[placeholder*='搜索']",
        "input[placeholder*='关键词']",
        "input",
    ]

    searched = False
    for selector in search_selectors:
        try:
            box = page.locator(selector).first
            if box.is_visible(timeout=3000):
                box.click(timeout=3000)
                box.fill("")
                page.wait_for_timeout(500)
                box.fill(blogger_name)
                page.keyboard.press("Enter")
                page.wait_for_timeout(5000)
                print(f"已搜索博主：{blogger_name}")
                searched = True
                break
        except Exception:
            pass

    if not searched:
        print("未找到搜索框")

    # 点击搜索结果进入详情页：优先捕获 popup，其次当前页跳转
    name_locator_candidates = [
        lambda: page.get_by_text(blogger_name, exact=True).first,
        lambda: page.get_by_text(blogger_name).first,
        lambda: page.locator(f"text={blogger_name}").first,
    ]

    old_url = page.url

    # 尝试 1：popup 方式
    for get_locator in name_locator_candidates:
        try:
            with page.expect_popup(timeout=5000) as popup_info:
                get_locator().click(timeout=5000)
            detail_page = popup_info.value
            detail_page.wait_for_load_state("domcontentloaded", timeout=20000)
            detail_page.wait_for_timeout(5000)

            if "blogger-detail" in detail_page.url:
                print(f"已通过搜索 popup 进入博主详情页：{blogger_name}")
                # 回写真实详情页 URL
                blogger["profile_url"] = detail_page.url
                return detail_page
            else:
                try:
                    detail_page.close()
                except Exception:
                    pass
        except Exception:
            pass

    # 尝试 2：当前页跳转
    for get_locator in name_locator_candidates:
        try:
            get_locator().click(timeout=5000)
            page.wait_for_timeout(5000)

            if "blogger-detail" in page.url:
                print(f"已在当前页跳转进入博主详情：{blogger_name}")
                blogger["profile_url"] = page.url
                return page
        except Exception:
            pass

    # 尝试 3：检查 context 中是否新增了详情页 tab
    for ctx_page in context.pages:
        try:
            if "blogger-detail" in ctx_page.url and ctx_page.url != old_url:
                ctx_page.wait_for_load_state("domcontentloaded", timeout=10000)
                ctx_page.wait_for_timeout(3000)
                ctx_page.bring_to_front()
                print(f"已在现有 tab 中定位到博主详情页：{blogger_name}")
                blogger["profile_url"] = ctx_page.url
                return ctx_page
        except Exception:
            pass

    raise RuntimeError(f"无法定位博主 {blogger_name} 的详情页")


def open_blogger_detail(page, blogger: dict):
    """
    点击博主昵称进入详情页。
    兼容三种情况：
    1. 当前页跳转到详情页
    2. 新开 tab / popup
    3. 点击后 popup 未被 expect_popup 捕获，则扫描 context.pages 找到新 tab

    优先路径：若 blogger 带 card_index，则在 .kol-info_detail 容器内精准点击该行，
    避免 page.get_by_text(name) 被导航/提示包/同名元素误匹配。
    点击成功后会回写真实详情页 URL 到 blogger['profile_url']。
    """
    name = blogger.get("blogger_name")

    if not name:
        raise RuntimeError("缺少 blogger_name，无法进入详情页")

    page.bring_to_front()
    page.wait_for_timeout(1000)

    old_url = page.url
    old_page_urls = set(p.url for p in page.context.pages)

    print(f"准备进入博主详情页：{name}")

    card_index = blogger.get("card_index")

    # 路径 0（首选）：在 .kol-info_detail 容器内精准点击该博主行的昵称 span
    if card_index is not None:
        try:
            target = (
                page.locator(".kol-info_detail")
                .nth(card_index)
                .locator(".d-text, span")
                .first
            )
            with page.expect_popup(timeout=8000) as popup_info:
                target.click(timeout=5000)
            detail_page = popup_info.value
            detail_page.wait_for_load_state("domcontentloaded", timeout=20000)
            detail_page.wait_for_timeout(5000)
            if "blogger-detail" in detail_page.url:
                blogger["profile_url"] = detail_page.url  # 回写真实详情页 URL
                print(f"[card_index={card_index}] 已打开详情页：{detail_page.url}")
                return detail_page
            else:
                print(f"[card_index={card_index}] popup URL 不含 blogger-detail：{detail_page.url}")
                try:
                    detail_page.close()
                except Exception:
                    pass
        except Exception as e:
            print(f"[card_index={card_index}] 精准点击失败，退化文本匹配路径：{type(e).__name__}: {e}")

    # 优先精确点击昵称文本
    try:
        with page.expect_popup(timeout=5000) as popup_info:
            page.get_by_text(name, exact=True).first.click(timeout=5000)
        detail_page = popup_info.value
        detail_page.wait_for_load_state("domcontentloaded", timeout=20000)
        detail_page.wait_for_timeout(5000)
        if "blogger-detail" in detail_page.url:
            blogger["profile_url"] = detail_page.url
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
            if "blogger-detail" in page.url:
                blogger["profile_url"] = page.url
            return page
    except Exception:
        pass

    # 模糊点击
    try:
        page.locator(f"text={name}").first.click(timeout=5000)
        page.wait_for_timeout(5000)

        if page.url != old_url:
            print(f"当前页已跳转详情页：{page.url}")
            if "blogger-detail" in page.url:
                blogger["profile_url"] = page.url
            return page
    except Exception:
        pass

    # Fallback：检查 context 中是否新增了详情页 tab（popup 未被 expect_popup 捕获的情况）
    page.wait_for_timeout(2000)
    for ctx_page in page.context.pages:
        try:
            if ctx_page.url in old_page_urls:
                continue
            if "blogger-detail" in ctx_page.url:
                ctx_page.wait_for_load_state("domcontentloaded", timeout=10000)
                ctx_page.wait_for_timeout(3000)
                ctx_page.bring_to_front()
                blogger["profile_url"] = ctx_page.url
                print(f"已在新 tab 中检测到详情页：{ctx_page.url}")
                return ctx_page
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

        # 蒲公英详情页粉丝数使用英文单位，如 "1.9w" / "8.9W"
        # 补上，避免被后面裸数字正则纯数字截断为 1 / 8（历史 fans_count Bug）
        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*[wW]", s)
        if m:
            return int(float(m.group(1)) * 10000)

        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*千", s)
        if m:
            return int(float(m.group(1)) * 1000)

        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*[kK]", s)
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

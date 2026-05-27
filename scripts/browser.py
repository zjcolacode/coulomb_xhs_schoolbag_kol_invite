from playwright.sync_api import sync_playwright


def connect_to_chrome(cdp_url: str):
    playwright = sync_playwright().start()
    browser = playwright.chromium.connect_over_cdp(cdp_url)

    if not browser.contexts:
        context = browser.new_context()
    else:
        context = browser.contexts[0]

    pages = context.pages
    page = pages[0] if pages else context.new_page()

    return playwright, browser, context, page


def get_or_open_pgy_page(context, home_url: str):
    for page in context.pages:
        if "pgy.xiaohongshu.com" in page.url:
            page.bring_to_front()
            return page

    page = context.new_page()
    page.goto(home_url, wait_until="domcontentloaded", timeout=60000)
    return page

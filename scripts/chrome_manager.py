import subprocess
import time
import requests
from pathlib import Path


CDP_URL = "http://127.0.0.1:9222/json/version"
PGY_HOME_URL = "https://pgy.xiaohongshu.com/solar/pre-trade/home"


def is_chrome_cdp_ready(timeout=3):
    try:
        r = requests.get(CDP_URL, timeout=timeout)
        if r.status_code == 200 and "webSocketDebuggerUrl" in r.text:
            return True
    except Exception:
        return False
    return False


def start_chrome():
    """
    自动启动带 9222 调试端口的 Chrome。
    """
    home = str(Path.home())
    user_data_dir = f"{home}/.config/openclaw-chrome-profile"

    cmd = [
        "nohup",
        "google-chrome",
        "--remote-debugging-address=127.0.0.1",
        "--remote-debugging-port=9222",
        "--remote-allow-origins=*",
        f"--user-data-dir={user_data_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        PGY_HOME_URL,
    ]

    log_file = open("/tmp/openclaw-chrome.log", "a")

    subprocess.Popen(
        cmd,
        stdout=log_file,
        stderr=log_file,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )

    print("已尝试启动 Chrome 9222...")
    print("Chrome 日志：/tmp/openclaw-chrome.log")


def ensure_chrome_ready(max_wait_seconds=30):
    """
    确保 Chrome 9222 可用。
    如果不可用，则自动启动。
    """
    if is_chrome_cdp_ready():
        print("Chrome 9222 已在线")
        return True

    print("Chrome 9222 未在线，准备自动启动 Chrome")
    start_chrome()

    start = time.time()
    while time.time() - start < max_wait_seconds:
        if is_chrome_cdp_ready():
            print("Chrome 9222 启动成功")
            return True
        time.sleep(1)

    print("Chrome 9222 启动超时")
    return False


if __name__ == "__main__":
    ok = ensure_chrome_ready()
    if not ok:
        raise SystemExit(1)

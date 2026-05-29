import os
import signal
import subprocess
import time
import requests
from pathlib import Path


CDP_URL = "http://127.0.0.1:9222/json/version"
PGY_HOME_URL = "https://pgy.xiaohongshu.com/solar/pre-trade/home"
# 本 Skill 专用的 Chrome 用户目录关键词，用于精准 kill 同 profile 实例
# （不会误杀用户自己的普通 Chrome 窗口）
USER_DATA_DIR_KEYWORD = "openclaw-chrome-profile"


def is_chrome_cdp_ready(timeout=3):
    try:
        r = requests.get(CDP_URL, timeout=timeout)
        if r.status_code == 200 and "webSocketDebuggerUrl" in r.text:
            return True
    except Exception:
        return False
    return False


def _list_existing_openclaw_chrome_pids() -> list:
    """列出使用 openclaw-chrome-profile 的 chrome 进程 PID。

    仅匹配本 Skill 的专用 user-data-dir，不会误杀用户身份下的其它 Chrome 进程。
    """
    try:
        result = subprocess.run(
            ["pgrep", "-f", USER_DATA_DIR_KEYWORD],
            capture_output=True,
            text=True,
            check=False,
        )
        pids = []
        for line in result.stdout.split():
            line = line.strip()
            if line.isdigit():
                pid = int(line)
                if pid != os.getpid():  # 除掉自己
                    pids.append(pid)
        return pids
    except Exception:
        return []


def kill_existing_openclaw_chrome() -> int:
    """精准清理使用 openclaw-chrome-profile 的 chrome 进程。

    返回被清理的进程数。SIGTERM 优先（允许干净退出），Fallback 到 SIGKILL。
    """
    pids = _list_existing_openclaw_chrome_pids()
    if not pids:
        return 0

    print(f"检测到 {len(pids)} 个旧 OpenClaw Chrome 进程（PID={pids}），自动清理中...")
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except PermissionError:
            print(f"  ⚠️ 无权限杀 PID={pid}（可能属于其它用户），跳过")
    time.sleep(2)

    # 检查是否还有残留，有则 SIGKILL
    remaining = _list_existing_openclaw_chrome_pids()
    for pid in remaining:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except PermissionError:
            pass
    if remaining:
        time.sleep(1)

    cleaned = len(pids)
    print(f"已清理 {cleaned} 个旧 OpenClaw Chrome 实例")
    return cleaned


def _has_display() -> bool:
    """检测是否有可用的 X11 显示环境（包括主动探测 X11 socket 主动补上 DISPLAY）。

    OpenClaw 启动子进程可能不会传 DISPLAY（导致 chrome 没有窗口）。
    本函数会：
    1. 优先看环境变量 DISPLAY，有则判断对应 socket 是否还在
    2. 环境变量没有 → 扫描 /tmp/.X11-unix/X<n>，有则主动 export DISPLAY=:n
       这样后续拉起的 google-chrome 会继承到这个 DISPLAY，能看到窗口。
    3. 都没有 → 返回 False，走 headless 兑底。
    """
    display = os.environ.get("DISPLAY", "").strip()
    if display:
        try:
            num = display.lstrip(":").split(".")[0]
            if num.isdigit() and Path(f"/tmp/.X11-unix/X{num}").exists():
                return True
        except Exception:
            pass
        # 环境变量有但 socket 不在 → 后面走 socket 扫描逻辑

    # 主动扫描 X11 socket（OpenClaw 子进程丢失 DISPLAY 的场景靠这里拾回 GUI）
    try:
        socket_dir = Path("/tmp/.X11-unix")
        if socket_dir.exists():
            candidates = sorted(
                p.name for p in socket_dir.iterdir()
                if p.name.startswith("X") and p.name[1:].isdigit()
            )
            if candidates:
                # 挑第一个（一般 X1 / X0）作为 DISPLAY 主动补上
                num = candidates[0][1:]
                os.environ["DISPLAY"] = f":{num}"
                print(f"环境变量 DISPLAY 未传入，主动探测到 X11 socket /tmp/.X11-unix/{candidates[0]}，补上 DISPLAY=:{num}。后续 Chrome 将以 GUI 模式启动。")
                return True
    except Exception:
        pass
    return False


def start_chrome(headless: bool = False):
    """
    自动启动带 9222 调试端口的 Chrome。

    headless=True 时使用 --headless=new，避免依赖 X11 显示环境（应用于 OpenClaw
    等无头容器/远程会话场景）。请注意：headless 模式下用户无法手动扫码
    登录，需提前在有 GUI 的环境中使用同 profile 登录过一次。
    """
    home = str(Path.home())
    user_data_dir = f"{home}/.config/{USER_DATA_DIR_KEYWORD}"

    cmd = [
        "nohup",
        "google-chrome",
        "--remote-debugging-address=127.0.0.1",
        "--remote-debugging-port=9222",
        "--remote-allow-origins=*",
        f"--user-data-dir={user_data_dir}",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    if headless:
        # 新版 headless（Chrome 109+）支持完整的 CDP、cookie 复用和页面渲染
        cmd += [
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",  # 根 / 容器用户场景兑底
            "--disable-dev-shm-usage",
            "--window-size=1920,1080",
        ]
    cmd.append(PGY_HOME_URL)

    log_file = open("/tmp/openclaw-chrome.log", "a")

    subprocess.Popen(
        cmd,
        stdout=log_file,
        stderr=log_file,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )

    mode_label = "headless" if headless else "GUI"
    print(f"已尝试启动 Chrome 9222（{mode_label} 模式）...")
    print("Chrome 日志：/tmp/openclaw-chrome.log")


def _wait_for_cdp(max_wait_seconds: int) -> bool:
    """轮询等待 9222 端口可用，最多 max_wait_seconds 秒。"""
    start = time.time()
    while time.time() - start < max_wait_seconds:
        if is_chrome_cdp_ready():
            return True
        time.sleep(1)
    return False


def ensure_chrome_ready(max_wait_seconds=30):
    """
    确保 Chrome 9222 可用。如果不可用，则自动启动。

    多重兑底逻辑（为了让 AI 数字员工完全自动运行，不需人工 kill chrome / 贴命令）：
    1. CDP 端口返回 200 → 直接返回 True
    2. 端口不通 + 有同 profile 进程在跑 → 自动清理后启动
    3. 端口不通 + 没有同 profile 进程 → 直接启动
    4. GUI 启动后超时 → 强制清理 + 重试一次
    5. 依然超时 → 切换到 headless 模式重拉（兑底 OpenClaw 这种无 DISPLAY 场景）
    另外：如果检测到环境本来就没有可用 X11 显示，直接从第 1 次就走 headless。
    """
    if is_chrome_cdp_ready():
        print("Chrome 9222 已在线")
        return True

    # 检查是否有占用同 profile 但未开启调试端口的旧实例
    existing = _list_existing_openclaw_chrome_pids()
    if existing:
        print(f"Chrome 9222 未在线，但检测到占用同 profile 的旧 Chrome 进程，需先清理")
        kill_existing_openclaw_chrome()
    else:
        print("Chrome 9222 未在线，准备自动启动 Chrome")

    # 环境探测：没有 DISPLAY 就直接走 headless，避免白费一轮 GUI 运行
    has_display = _has_display()
    if not has_display:
        print("检测到当前环境无可用 X11 DISPLAY，直接走 headless 模式启动 Chrome")

    start_chrome(headless=not has_display)
    if _wait_for_cdp(max_wait_seconds):
        print("Chrome 9222 启动成功")
        return True

    # 兑底 1：如果首次启动 30s 仍不通，可能是启动过程中出现了 race（如中间有旧实例启动起来）
    # 强制清理并重试一次
    print("Chrome 9222 启动超时，自动强制清理后重试...")
    kill_existing_openclaw_chrome()
    start_chrome(headless=not has_display)
    if _wait_for_cdp(max_wait_seconds):
        print("Chrome 9222 启动成功（重试后）")
        return True

    # 兑底 2：如果刚才是 GUI 模式启动失败（例如环境看似有 DISPLAY 但实际 X server 不可用），
    # 切换到 headless 再试一次。主要兑底 OpenClaw 这种远程/容器环境。
    if has_display:
        print("«兑底» GUI 模式启动失败，切换到 headless 模式重试...")
        kill_existing_openclaw_chrome()
        start_chrome(headless=True)
        if _wait_for_cdp(max_wait_seconds):
            print("Chrome 9222 启动成功（headless 兑底）")
            return True

    print("❌ Chrome 9222 多次重试后仍无法启动")
    print("   请查看 /tmp/openclaw-chrome.log 获取详细错误。")
    print("   常见原因：google-chrome 未安装 / 环境中缺少 chromium 依赖库。")
    return False


if __name__ == "__main__":
    ok = ensure_chrome_ready()
    if not ok:
        raise SystemExit(1)

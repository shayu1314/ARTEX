"""匿名会话 — 所有 HTTP 请求自动走 Tor，无代理则拒绝发送。

用法:
    from anon_session import AnonSession

    sess = AnonSession()
    r = sess.get("https://target.com/api/user")  # 自动走 Tor

    # 查看当前出口 IP
    print(sess.whoami())

    # 换线路（获得新出口 IP）
    sess.new_circuit()

迁移现有脚本:
    # 旧代码
    sess = requests.Session()
    # 新代码（只改这一行，其他全不动）
    sess = AnonSession()
"""
import os
import socket
import time
import warnings
from typing import Any

import requests

TOR_SOCKS_PORT = int(os.environ.get("TOR_SOCKS_PORT", "9050"))
TOR_CONTROL_PORT = int(os.environ.get("TOR_CONTROL_PORT", "9051"))
TOR_PASSWORD = os.environ.get("TOR_PASSWORD", f"pentest_{time.strftime('%Y')}")

# 不走代理的目标（IP 检测服务、回环）
_SKIP_HOSTS = frozenset({
    "127.0.0.1", "localhost", "::1",
    "ipify.org", "api.ipify.org",
    "check.torproject.org",
    "am.i.mullvad.net",
})


def _tor_available(port: int = TOR_SOCKS_PORT) -> bool:
    """检查 Tor SOCKS 端口是否在监听。"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2)
        s.connect(("127.0.0.1", port))
        s.close()
        return True
    except (OSError, ConnectionRefusedError):
        return False


def _tor_proxies(port: int = TOR_SOCKS_PORT) -> dict:
    """返回 Tor SOCKS5h 代理字典。
    
    关键: 用 socks5h 而不是 socks5！
    socks5h = 远端 DNS 解析（DNS 查询也走 Tor）
    socks5  = 本地 DNS 解析（DNS 泄露真实 IP！）
    """
    return {
        "http": f"socks5h://127.0.0.1:{port}",
        "https": f"socks5h://127.0.0.1:{port}",
    }


def _new_circuit(port: int = TOR_CONTROL_PORT, password: str = TOR_PASSWORD) -> bool:
    """通过 Tor ControlPort 请求换线路。"""
    try:
        from stem import Signal
        from stem.control import Controller
        with Controller.from_port(port=port) as ctl:
            ctl.authenticate(password)
            ctl.signal(Signal.NEWNYM)
        time.sleep(1)
        return True
    except Exception:
        return False


def _should_skip(url: str) -> bool:
    """判断目标是否应跳过代理（回环/IP检测服务）。"""
    try:
        from urllib.parse import urlparse
        host = (urlparse(url).hostname or "").lower()
        return host in _SKIP_HOSTS
    except Exception:
        return False


class AnonSession(requests.Session):
    """强制匿名的 HTTP 会话。

    核心机制:
    - 所有请求自动注入 Tor SOCKS5h 代理
    - Tor 不可用时，refuse_bare=True 直接拒绝发送
    - DNS 强制走 socks5h 远端解析，防止 DNS 泄露
    - 自带伪装 User-Agent
    """

    def __init__(
        self,
        *,
        force_tor: bool = True,
        refuse_bare: bool = True,
        tor_port: int = TOR_SOCKS_PORT,
        timeout: int = 30,
    ):
        super().__init__()
        self.force_tor = force_tor
        self.refuse_bare = refuse_bare
        self.tor_port = tor_port
        self.default_timeout = timeout

        # 伪装 User-Agent
        self.headers["User-Agent"] = (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/128.0.0.0 Safari/537.36"
        )
        self.verify = False
        warnings.filterwarnings("ignore", message="Unverified HTTPS request")

    def _get_proxies(self, url: str) -> dict | None:
        """选择代理。"""
        if _should_skip(url):
            return None

        if _tor_available(self.tor_port):
            return _tor_proxies(self.tor_port)

        if self.refuse_bare:
            raise ConnectionError(
                "Tor 未运行，refuse_bare=True，拒绝裸连。\n"
                "启动 Tor: bash tor_guard.sh start"
            )

        warnings.warn("⚠️ Tor 不可用，本次请求将暴露真实 IP!", RuntimeWarning)
        return None

    def request(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        """拦截所有请求，自动注入 Tor 代理。"""
        if "proxies" not in kwargs or not kwargs["proxies"]:
            px = self._get_proxies(url)
            if px:
                kwargs["proxies"] = px

        kwargs.setdefault("timeout", self.default_timeout)

        # ★ 关键：确保 socks5 → socks5h（防 DNS 泄露）
        px = kwargs.get("proxies") or {}
        for key in ("http", "https"):
            val = px.get(key, "")
            if val.startswith("socks5://") and not val.startswith("socks5h://"):
                px[key] = "socks5h://" + val[len("socks5://"):]
        if px:
            kwargs["proxies"] = px

        return super().request(method, url, **kwargs)

    def new_circuit(self) -> bool:
        """切换 Tor 线路（获得新出口 IP）。"""
        return _new_circuit()

    def whoami(self) -> dict:
        """查询当前出口 IP。"""
        result = {}
        try:
            r = requests.get("https://api.ipify.org", timeout=10, verify=False)
            result["real_ip"] = r.text.strip()
        except Exception:
            result["real_ip"] = "?"

        try:
            px = _tor_proxies(self.tor_port)
            r = requests.get("https://api.ipify.org", proxies=px, timeout=15, verify=False)
            result["exit_ip"] = r.text.strip()
        except Exception as e:
            result["exit_ip"] = f"error: {e}"

        result["anonymous"] = result.get("real_ip") != result.get("exit_ip")

        try:
            r = requests.get("https://check.torproject.org/api/ip",
                             proxies=px, timeout=15, verify=False)
            result["is_tor"] = r.json().get("IsTor", False)
        except Exception:
            result["is_tor"] = None

        return result


# === 快捷函数 ===

def get_anon_proxies(tor_port: int = TOR_SOCKS_PORT) -> dict:
    """一行获取 Tor 代理字典，给不想改 Session 的脚本用。

    用法:
        proxies = get_anon_proxies()
        requests.get(url, proxies=proxies)
    """
    if _tor_available(tor_port):
        return _tor_proxies(tor_port)
    raise ConnectionError("Tor 未运行。bash tor_guard.sh start")


def patch_session(sess: requests.Session) -> requests.Session:
    """给现有 Session 打补丁，注入 Tor 代理。

    最小改动迁移:
        sess = requests.Session()
        patch_session(sess)   # 加这一行
        # 后续 sess.get/post 自动走 Tor
    """
    original = sess.request

    def _patched(method: str, url: str, **kwargs) -> requests.Response:
        if "proxies" not in kwargs or not kwargs["proxies"]:
            if not _should_skip(url):
                try:
                    kwargs["proxies"] = get_anon_proxies()
                except ConnectionError:
                    raise
        kwargs.setdefault("timeout", 30)
        return original(method, url, **kwargs)

    sess.request = _patched
    return sess


if __name__ == "__main__":
    sess = AnonSession(refuse_bare=False)
    info = sess.whoami()
    anon = "✅ 匿名" if info.get("anonymous") else "❌ 暴露"
    print(f"状态: {anon}")
    print(f"真实 IP: {info.get('real_ip')}")
    print(f"出口 IP: {info.get('exit_ip')}")
    print(f"Tor: {info.get('is_tor')}")

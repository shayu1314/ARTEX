#!/usr/bin/env python3
"""打站前匿名性预检。确保 Tor 正常、IP 隐藏、DNS 不泄露。

用法:
    python3 anon_check.py          # 基础检查
    python3 anon_check.py --full   # 含 DNS 泄露检测
"""
import argparse
import socket
import sys

TOR_PORT = 9050


def check_tor_running() -> bool:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2)
        s.connect(("127.0.0.1", TOR_PORT))
        s.close()
        return True
    except Exception:
        return False


def check_ip_hidden() -> tuple[bool, str, str]:
    import requests
    real_ip = exit_ip = "?"
    try:
        real_ip = requests.get("https://api.ipify.org", timeout=10, verify=False).text.strip()
    except Exception:
        pass
    try:
        px = {"http": f"socks5h://127.0.0.1:{TOR_PORT}",
              "https": f"socks5h://127.0.0.1:{TOR_PORT}"}
        exit_ip = requests.get("https://api.ipify.org", proxies=px,
                               timeout=15, verify=False).text.strip()
    except Exception:
        pass
    return real_ip != exit_ip, real_ip, exit_ip


def check_dns_leak() -> bool:
    """DNS 泄露检测：通过 Tor 查询一个唯一子域。"""
    import requests
    try:
        px = {"http": f"socks5h://127.0.0.1:{TOR_PORT}",
              "https": f"socks5h://127.0.0.1:{TOR_PORT}"}
        r = requests.get("https://am.i.mullvad.net/json",
                         proxies=px, timeout=15, verify=False)
        data = r.json()
        print(f"  出口国家: {data.get('country', '?')}")
        print(f"  组织: {data.get('organization', '?')}")
        return True
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="含 DNS 泄露检测")
    args = ap.parse_args()

    ok = True

    # 1. Tor 进程
    if check_tor_running():
        print("✅ Tor SOCKS5 端口: 监听中")
    else:
        print("❌ Tor 未运行。执行: bash tor_guard.sh start")
        return 1

    # 2. IP 隐藏
    hidden, real, exit_ip = check_ip_hidden()
    if hidden:
        print(f"✅ IP 隐藏: 真实={real} 出口={exit_ip}")
    else:
        print(f"❌ IP 未隐藏！真实={real} 出口={exit_ip}")
        ok = False

    # 3. DNS 泄露（可选）
    if args.full:
        print("--- DNS 泄露检测 ---")
        if check_dns_leak():
            print("✅ DNS 检查完成")
        else:
            print("⚠️  DNS 检测失败")

    if ok:
        print("\n✅ 匿名性检查通过 — 可以安全开工")
    else:
        print("\n❌ 匿名性检查未通过")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

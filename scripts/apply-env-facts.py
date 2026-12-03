#!/usr/bin/env python3
"""给 agent 注入「运行环境事实」块（幂等，可回滚）。

为什么必须注入：
    平台自带的提示词完全没写"命令跑在 Windows 上"。实测后果是 agent 反复执行
    `ls -la /usr/bin/`、'find / -name ffuf'、'apt install ffuf'，然后宣布
    "下一步安装 ffuf"——在 Windows 上永远找不到，于是整轮空转（实测某任务
    488 次模型调用 / 1470 万输入 token，产出 0 条已验证发现）。

这块提示词做的事：
    1) 说明操作系统与 shell（Windows + PowerShell/cmd + Git Bash 的存在）；
    2) 列出本机真实可用的工具与绝对路径（Nmap / redteam 工具箱 / Python）；
    3) 禁止 Linux 路径与包管理器写法，给出 Windows 等价命令（dir / where / Get-ChildItem）；
    4) 明文禁止"反复尝试安装工具"，要求改用工具箱里已有的等价工具；
    5) 加一条反空转约束：同一个动作重复两次未获新信息就必须换方法。
    6) 附 WAF 被拦时的正确姿势（降速 + 换信道 + 换变体，而非硬刷）。

幂等：块首有 MARKER，已注入则原地更新。
回滚：python scripts/apply-env-facts.py --revert
"""
from __future__ import annotations

import io
import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("TGSEC_API", "http://127.0.0.1:8787")
USER = os.environ.get("TGSEC_USER", "TGSEC")
PASS = os.environ.get("TGSEC_PASS", "<你的登录口令>")
MARKER = "运行环境事实（每次动手前先读一遍"
START = "━━ " + MARKER
END = "━━ 运行环境事实结束 ━━"

BLOCK = START + """，别猜）━━

- 你的命令执行在 **macOS (darwin, Apple Silicon)** 上，shell 是 zsh / bash（Unix 环境）。
  **不是 Windows**：没有 PowerShell、cmd.exe、`C:\` 盘符、`where.exe`、`certutil`。
- 本机已装工具（**直接用绝对路径，不要尝试安装**）：
  * homebrew：`/opt/homebrew/bin/`（go、python3、curl、nmap 等）
  * 渗透工具箱：`/Users/robot/Documents/artex-src/redteam/toolkit/`（chisel / frpc / suo5 等）
  * Python3：`/usr/bin/python3` 或 `/opt/homebrew/bin/python3`
  * 自带：`curl`、`openssl`、`ssh`、`dig`、`tar`、`nslookup`、`nc`
- 路径与命令写法：
  * Unix 路径：`/Users/...`、`/tmp/...`、`/opt/homebrew/...`；**不要用** `C:\...`、`dir`、`where`
    （会报 "command not found"）。
  * 列目录：`ls`；找文件：`find` / `which`；不要 `dir`、`Get-ChildItem`。
  * 包管理器是 `brew`（不是 apt/yum）；装工具前先 `which <tool>` 或 `brew list <tool>` 确认。
- **工具缺失时的正确动作**：先 `which <tool>`，再查上面工具箱路径；找不到就用**等价替代**
  （ffuf 代 dirb、nuclei 代 nikto、httpx 代自写探针、python 代 perl）。
  **禁止连续两次以上尝试安装同一个工具**，也禁止把"下一步安装 xx"当成结论输出。
- **反空转约束**：同一个动作（同一条命令/同一组参数）连续两次没有获得新信息 →
  必须换方法（换工具、换路径、换参数位置、换目标入口），并在 fact 里写清"换了什么、为什么"。
- 打远程 Windows/Linux 服务漏洞时：命令仍在本机 macOS 执行，通过网络协议（HTTP / ssh / SMB 客户端）
  去打，不要在本地找 Windows 二进制（.exe）。
- 遇到 WAF 拦截（400/403/拦截页/超时）：**降速到 ≥3 秒/请求**，并至少换满 5 种变体
  （编码绕过 / 参数换位置 query→body→header→cookie / 换入口 源站 IP+Host 或 staging 子域 /
  换信道 代理池 / 换时序 分块或 HTTP2）之后才允许标记 blocked。

""" + END + "\n"

TARGETS = ["worker", "planner", "pentest", "mainagent", "reporter", "goals", "retester"]


def call(path: str, method: str = "GET", body: dict | None = None, token: str = "") -> dict:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json; charset=utf-8")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read().decode("utf-8"))


def strip_block(text: str) -> str:
    if START not in text:
        return text
    i = text.index(START)
    body = text[i:]
    j = body.find(END)
    if j < 0:
        return text[:i].rstrip() + "\n"
    return (text[:i] + body[j + len(END):]).strip() + "\n"


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass
    revert = "--revert" in sys.argv
    token = call("/api/auth/login", "POST", {"username": USER, "password": PASS})["token"]
    print("登录 OK；模式 = %s" % ("回滚" if revert else "注入/更新"))
    for key in TARGETS:
        try:
            cur = call("/api/agents/" + key, token=token)
        except urllib.error.HTTPError as e:
            print("%-9s 读取失败 HTTP %s" % (key, e.code))
            continue
        prompt = cur.get("prompt") or ""
        new = strip_block(prompt).rstrip() + "\n\n" + ("" if revert else BLOCK)
        if new == prompt:
            print("%-9s 无变化（%d 字）" % (key, len(prompt)))
            continue
        note = "移除运行环境事实块" if revert else "注入运行环境事实（Windows/工具路径/反空转/WAF 节奏）"
        try:
            r = call("/api/agents/%s/prompt" % key, "PUT", {"template": new, "note": note}, token)
            print("%-9s %s：%d → %d 字，版本 v%s" % (key, "已回滚" if revert else "已注入",
                                                  len(prompt), len(new), r.get("version")))
        except urllib.error.HTTPError as e:
            print("%-9s 写入失败 HTTP %s" % (key, e.code))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

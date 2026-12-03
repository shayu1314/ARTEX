#!/usr/bin/env python3
"""把「知识库与证据纪律」钩子注入 agent 系统提示词（吸收 TGSEC-Qtzuu 的提示词层）。

为什么不写死在代码里：ARTEX 的 agent 提示词是**库里带版本的模板**（UI 可编辑、可回溯、
可 reset 回内置默认）。要吸收提示词层，正确做法是往模板追加一段——改完立刻生效、
有版本历史、出错能回退；而不是改 Go 代码里的内置种子（那要重编二进制且影响所有实例）。

注入的四个 agent（各自最需要的角度）：
    pentest  面向用户的渗透助手：何时该查库、证据纪律
    planner  规划者：定方向前先查同类案例，避免重复劳动
    worker   执行者：工具台 + 账本记账，扫描器输出标待确认
    reporter 报告撰写：证据三角与脱敏

幂等：已含标记 `知识库与证据纪律` 就跳过，不会重复追加。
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
MARKER = "知识库与证据纪律"

BLOCK = """

━━ 知识库与证据纪律（TGSEC 社区专属版内置 · 吸收自 TGSEC-Qtzuu）━━

**先查库，再动手。** 需要手法、同类案例、组件/版本洞时，调工具 `tgsec_kb`：
`mode=route` 用任务原话定位该读的域（例：「客户后台 SQL 注入 怎么打」→ web-injection / auth-security）；
`mode=read` 读具体文件（知识库相对路径，如 `domains/CASE-INDEX.md`）。
命中域后，同面 `case-lessons/` **至少读 1 篇**再开打。固定入口：`MASTER.md`（主题矩阵）·
`ROUTING.md`（关键词表）· `domains/CASE-INDEX.md`（实战案例总目录）。
知识库根：`kb/tgsec-qtzuu/`；路由表：`skills/tgsec-kb/routing.json`。

**工具台在技能里。** 探测脚本（sqli_detector / xss_detector / idor_scanner / jwt_attack /
subdomain_enum / port_scanner / waf_detect / chain_scan…）、payload 库与字典都在
`kb/tgsec-qtzuu/.claude/skills/pentest-redteam/`（详见技能 `tgsec-offensive`）。
**扫描器输出一律标「待确认」**——人工复现过才允许写成发现。

**证据三角。** 长任务用 `tgsec_case_ledger` 记账：`hypothesis` 必须写清「什么现象能推翻它」；
`evidence` 分 `observation / reproduction / impact`（artifact 必须是真实存在的文件）；
三角齐了才允许 `verdict=confirmed`。缺哪一角，账本会直接告诉你。

**边界与脱敏。** 只对用户声明的授权范围操作，不扩大到未点名资产；报告与日志里的
Token / 口令 / 密钥 / 真实手机号一律 `[REDACTED]`，**原文全文不入库**，只沉淀提炼层。
"""

TARGETS = {
    "pentest": "追加知识库与证据纪律钩子（TGSEC-Qtzuu 吸收）",
    "planner": "追加知识库路由钩子（先查同类案例再定方向）",
    "worker": "追加工具台与账本钩子（扫描器输出标待确认）",
    "reporter": "追加证据三角与脱敏钩子",
}


def call(path: str, method: str = "GET", body: dict | None = None, token: str = "") -> dict:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json; charset=utf-8")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass
    token = call("/api/auth/login", "POST", {"username": USER, "password": PASS})["token"]
    print("登录 OK")

    for key, note in TARGETS.items():
        try:
            a = call("/api/agents/" + key, token=token)
        except urllib.error.HTTPError as e:
            print("%-9s 读取失败 HTTP %s" % (key, e.code))
            continue
        prompt = a.get("prompt") or ""
        if MARKER in prompt:
            print("%-9s 已含钩子，跳过（长度 %d）" % (key, len(prompt)))
            continue
        new = prompt.rstrip() + BLOCK
        try:
            r = call("/api/agents/%s/prompt" % key, "PUT", {"template": new, "note": note}, token)
            print("%-9s 已注入：%d → %d 字，版本 v%s" % (key, len(prompt), len(new), r.get("version")))
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", "replace")[:200]
            except Exception:
                pass
            print("%-9s 注入失败 HTTP %s %s" % (key, e.code, detail))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

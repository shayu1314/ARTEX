---
name: tor-anonymity
description: 打靶与侦察时用 Tor 匿名出口保护真实 IP；被 WAF/目标限速、封禁、临时拉黑时换出口 IP 再继续
whenToUse: 开始打靶前、需要隐藏真实 IP、被限速/封禁/拉黑、要换 IP 继续打
role: worker
enabled: true
---

# Tor 匿名出口（保护真实 IP）

## 什么时候用
- **开始打目标前**：先启动 Tor，让后续流量走匿名出口，不暴露真实 IP
- **被 WAF/目标限速、封禁、临时拉黑时**：换出口 IP 再继续，别在同一 IP 硬刷

## 脚本位置（macOS 本机）
```
TOR="/Users/robot/Documents/artex-src/redteam/tor/tor_guard.sh"
```

## 常用命令
| 命令 | 作用 |
|---|---|
| `bash $TOR status` | 看 Tor 状态 + 当前出口 IP |
| `bash $TOR start` | 启动 Tor（首次先 `bash $TOR install` 装 Tor） |
| `bash $TOR newcircuit` | 不重启，换一条线路（约 2 秒换 IP） |
| `bash $TOR restart` | 重启 Tor（约 10 秒，保证换 IP） |
| `bash $TOR check` | 全面匿名性检查（DNS 泄露 / 是否裸连） |

## 走代理的方式（防 DNS 泄露，必须用 socks5h）
- **curl**：`curl --socks5-hostname 127.0.0.1:9050 <目标>`
  （用 `--socks5-hostname`，不是 `--socks5`——后者 DNS 在本机解析会泄露目标）
- **Python**：`proxies={"http":"socks5h://127.0.0.1:9050","https":"socks5h://127.0.0.1:9050"}`
- **Python 匿名会话**：`from anon_session import AnonSession; sess = AnonSession()`（Tor 挂了会拒绝发送，不裸连）

## 被限速/封禁的正确姿势
1. 先 `bash $TOR newcircuit` 换出口 IP
2. 换完再继续，降速到 ≥3 秒/请求
3. 不要在同一 IP 硬刷（会触发更严厉封禁）；连续被拦 ≥5 次才允许标记 blocked

## 注意
- Tor 只代理 HTTP/HTTPS 流量；端口扫描（nmap SYN）不走 Tor，需另用 proxychains
- 换 IP 后旧会话/旧 Cookie 可能失效，需要重建会话

---
name: tun-fakeip-detection
description: 判断一个"资产 IP"是否只是本机 TUN 代理（Clash/Surge fake-IP 模式）的假 IP 而非真实基础设施。适用于：目标/资产 IP 落在 198.18.0.0/15、nmap 显示某 C 段全端口开放、或"域名解析出 198.18.x.x"的场景。避免对 fake-IP 池做无意义扫描和把 TUN 噪声记成资产。
---
## 何时用
- 资产库/扫描结果里出现 198.18.0.0/15 段的 IP（RFC2544 基准段，公网不可路由）
- nmap 对某 C 段显示"所有端口 open"（TUN 设备 TCP 全应答）
- dig 本机解析任意域名都返回 198.18.x.x

## 判定三步（1 分钟出结论）
1. `dig +short example.com`、`dig +short baidu.com`——公网大站也返回 198.18.x.x ⇒ 本机 DNS 被 TUN 劫持成 fake-IP 模式，实锤。
2. `route -n get <可疑IP>` + `ifconfig | grep -A2 utun`——若网关是 198.18.0.1/utun 接口且路由表 0/1+128/1 都指向它 ⇒ 全局 TUN 接管，根本不存在"直连"。
3. HTTP 层验证：`curl -s --max-time 6 -o /dev/null -w "%{http_code}" http://<IP>:<port>/`——未映射 fake-IP 表现为秒断（curl rc=52 空回复或 rc=56 reset，<1s、0 字节）；真实服务会给出完整 HTTP 响应。

## 关键坑
- nmap 对 TUN 设备扫描 = 全端口开放假象，绝不能据此登记资产（本例 198.18.0.29 的 "80/8080 http" 即误报）。
- 已映射的 fake-IP（如域名对应那个）连上去返回的是**经代理→真实CDN** 的响应，看 cf-ray/server 头即可识别（不是源站直连）；证书 issuer 为 Google Trust Services/CF universal SSL 也说明还在 CDN 层。
- UDealProxy 等远程代理无法路由 198.18 段（黑洞/超时/601），要验证 fake-IP 只能从本机发。
- 公网 DNS 真相用 DoH 经代理查：`curl -x "$PROXY" -s "https://dns.google/resolve?name=<域名>&type=A"`（注意代理有目标白名单，范围外会 601）。
- 随机 fake-IP 可能映射到无关域名（曾见 198.18.1.77 返回 Apple CDN 的 404），别被带偏。

## 结论写法
把"全段为 fake-IP 池、某 IP 系误报、后续勿再扫该段"明确写进 fact，防止后续 worker 空转。
---
name: cf-port-cluster-identification
description: 判断 Cloudflare 前置域名在 2052/2053/2082/2083/2086/2087/2095/2096/8080/8443/8880 端口的响应是真实 cPanel/WHM/webmail 面板还是 CF 边缘自身行为。当子域端口扫描发现这些端口有 301/400 响应、疑似 cPanel 托管面板时使用，避免把 CF 代理端口行为误判为真实面板。
---
# CF 代理端口簇判读：区分 Cloudflare 边缘行为与真实 cPanel 面板

## 什么时候用
对 Cloudflare 前置（橙云）域名做端口扫描，发现 2052-2096/8080/8443/8880 有 301/400 响应，疑似 cPanel/WHM/webmail 时。**这些端口本身就是 CF 支持的代理端口，CF 在上面有边缘服务，响应≠源站面板。**

## CF 边缘行为三件套（误判源）
| 请求 | 响应 | 本质 |
|---|---|---|
| HTTP 代理端口（80/8080/8880/2052/2082/2086/2095）+ `http://` | 301 167B，`<center>cloudflare</center>`，Location: `https://域名/`，Server: cloudflare，CF-RAY 有值 | CF Always-Use-HTTPS（域级设置） |
| HTTPS 代理端口（443/2053/2083/2087/2096/8443）+ `http://` | 400 253B "The plain HTTP request was sent to HTTPS port"，Server: cloudflare | CF TLS 端口收明文 |
| HTTPS 代理端口 + `https://` | 522 16B `error code: 522` | **CF 向源站同端口建连失败——源站无监听**（这是最有价值的信号：证明转发通道存在但源站端口死） |
| HTTP 代理端口 + `https://` | 000（TLS 失败） | 该端口无 TLS 监听 |

## 真实 cPanel/WHM/webmail 的判据（缺一即假）
- 响应头 `Server: cpsrvd/11.x.x` 或 cPanel 登录页含 `cPanel/WebHostManager`、`XSRF` token 表单
- 登录表单 action 指向 `/login/`、`cpsess` 会话路径
- 401/200 且非 CF 错误页尺寸

## 判读流程（4 步坐实）
1. **双协议全量打**：11 端口 × http/https，记录 状态码+size+redirect+Server 头。命中三件套即高度疑似 CF 行为。
2. **对照组**：拿同 CF 账号下另一子域（已知非面板）打同端口。同款 301/400/522 → 证明是 CF 对任意橙云域名的通用行为，非目标特有。
3. **CF 边缘路径验证**：`curl https://目标:2083/cdn-cgi/trace` 返回 200 + `h=目标` → 端口上只有 CF 边缘逻辑活着；同时 `https://目标:2083/` 仍 522 → 源站方向死。两者并存 = 纯 CF 边缘。
4. **源站直连**：绕 CF 用源站 IP 打 2082/2083/2086/2087/2095/2096（Host 头带域名）。全部 000 → 源站无 cPanel。注意：**源站是 Windows 主机时结构性排除 cPanel**（cPanel 仅 Linux）。

## 坑点
- 522 的 `cf-ray` 是正常值且 `alt-svc: h3=":端口"` 会回显端口号——别把 522 当成"服务存在但慢"，它是 CF→源站连接失败的直接证据。
- 住宅代理出口对非常用端口不稳定，偶发 000/502-0B 抖动：重试 2 次再下结论；重试后恢复 301/522 才算数。
- 换 TLS 指纹（curl_cffi impersonate）对 522 无效——522 的根因在源站，与客户端指纹无关。
- FOFA/Hunter 等测绘数据记录的这些端口 301/400 大概率就是扫的 CF 边缘 IP，勿直接当面板证据。
- CF WAF 在所有代理端口上都生效：路径带 XSS payload 会收到 403 5189B/5213B "Attention Required! | Cloudflare" 拦截页（与 443 同款），判读时要区分"WAF 拦截"与"源站响应"。
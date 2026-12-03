---
name: kbc-frontend-alive-backend-dead-check
description: 判定「管理面板/前端仍在线但后端已下线或迁移」的复核方法论：当历史 finding 依赖某后端端点（如上传零鉴权写）而后续整面 404 时，用四步矩阵确认后端真死、前端是否迁移，避免把前端 200 误判为后端存活，也避免被 CDN/代理的伪 404 误导。适用于 Vercel/Netlify/DO App 承载的 SPA 管理面板。
---
## 什么时候用
历史 finding 的证据端点（如 POST /api/v1/uploads 零鉴权写）后续实测 404，需要判定：①后端是整体下线还是被 CF/代理挡；②前端是否已迁移到新后端（迁了就换新端点重打）；③是否只是地址变了。

## 步骤

### 1. 前端真身复核（确认面板本身还活着）
按历史已验证的绕 CDN 通道复打前端（Vercel 常用 socks5:// 本地解析 + --resolve 绑源站 IP，socks5h 会被代理解析覆盖而落 CDN 308）：
```bash
curl -x socks5://127.0.0.1:9050 --resolve <front-host>:443:<vercel_ip> \
  -o /dev/null -w "code=%{http_code} vercel=%header{x-vercel-id}\n" https://<front-host>/
```
再打历史导航路由（/login /merchants /advert 等）确认前端完整；记录 404 的单条路由属构建差异不算下线。

### 2. 前端代码静态分析（判定"是否迁移"——最关键）
拉首页 HTML 引用的全部 Next.js chunk（/_next/static/chunks/*.js），grep API base：
```bash
grep -ohE 'baseURL:"[^"]*"|"[^"]*prestmit[^"]*"|concat\("[a-z/]*"\)' chunks/*.js | sort -u
```
- 命中旧 baseURL（如 https://old.org/api）→ **未迁移**，后端死则整条链死
- 命中新域名/baseURL → 已迁移，去新域重打（这才是真发现）
- 同时核对 AES/签名 key、x-api-key、登录路径的 chunk hash 是否变过（内容寻址 hash 变=重新部署过）

### 3. 后端源站级 404 确认（区分"源站 404" vs "CDN 拦截"）
经 CDN 通道打后端多路径，看响应头：
```bash
curl -s --socks5-hostname 127.0.0.1:9050 -o /dev/null \
  -w "%{http_code} do_orig=%header{x-do-orig-status}\n" https://<api-host>/
```
`x-do-orig-status: 404` = 源站自己返回 404（真下线）；CF 拦截页/308/1020 才是边缘层问题。覆盖 ≥5 条路径含根路径、登录、读面、OPTIONS 上传。

### 4. "迁到 Vercel/新 IP"假设的 SNI 证伪矩阵
把旧域名 --resolve 绑到候选新 IP（Vercel 常用 76.76.21.142/.21/.61/.164）：
- SSL_ERROR_SYSCALL/拒握手 = 该域无此 IP 项目绑定（未迁移）
- 200 + x-vercel-id = 确实迁到了该 Vercel 项目（重大发现）
再 DoH（1.1.1.1/dns-query）取旧域 A 记录，把非 CDN 的源站 IP --resolve 直连；TCP 超时=源站防火墙仅放行 CDN 回源（与历史事实对齐）。

### 5. 新部署枚举（CT 差分）
```bash
curl -s "https://crt.sh/?q=<root_domain>&output=json"  # 重试 3 次，限流时 sleep 15
```
比对历史已知子域集：无新增名/无 *.vercel.app = 无新部署；有新增立即 httpx 存活+指纹。

## 坑点
- UDealProxy 可能整段 401 死，用 Tor 兜底；Tor 的 socks5://（本地解析）形态才吃 --resolve
- Vercel 对未绑定 SNI 是 RST 而非 404，curl 显示 code=000 + SSL_ERROR_SYSCALL
- crt.sh JSON 常限流返回 [[ ]]/502，需重试 + sleep；*.vercel.app 默认域不在 CT 里，CT 查不到它属正常
- Next.js 客户端路由 GET 全部 200 空壳，不能靠 200 判定页面有内容
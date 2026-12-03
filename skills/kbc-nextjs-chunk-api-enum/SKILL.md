---
name: kbc-nextjs-chunk-api-enum
description: 拿不到 API 文档、需要枚举 Next.js 前端应用全部真实后端 API 端点时使用：从 _buildManifest.js 与全部 chunk 中静态提取 API 调用（concat(base,"/path") 模式）、按 reference/ULID 查询的路径模板、硬编码第三方 API key。适用于任何 Next.js 站点的攻击面侦察。
---
# Next.js Chunk 静态逆向 API 端点清单

## When To Use
- 目标是 Next.js 前端（`/_next/static/chunks/`），后端 API 文档拿不到（无 swagger/llms.txt）
- 需要完整、真实的端点清单（比目录爆破准：这些是前端实际调用的路由）
- 需要找前端硬编码的第三方 API key（x-api-key、Firebase、Pusher app_key 等）

## Steps
1. 拉首页，抠出 buildId 与 chunk 列表：
   `grep -o '/_next/static/[^"]*\.js' index.html`
2. 拉 `_buildManifest.js`：路径 `/_next/static/<buildId>/_buildManifest.js`，正则 `static/chunks/([a-zA-Z0-9_/\[\]@.-]+-[a-f0-9]{8,}\.js)` 拿全部页面 chunk 全集（首页只暴露一部分，manifest 才是全量）。
3. 下载全部 chunk（走代理、限速），然后两种提取模式：
   - **API 函数模式**：`(\w+)\s*=\s*async[^=]{0,80}?\{[^}]{0,200}?concat\(\w+\.tW\.(v1|v2),"([^"]+)"\)` → 函数名 + 版本基址 + 路径（`i.tW.v2` 是 API base 配置对象，变量名可能是 i/x/s，`.tW` 固定出现）
   - **路径模板模式**：`concat\(任意,"(/xxx/\{param\}")` → 带 `{reference}`/`{id}` 的路径模板（fetch-codes/{reference} 类按引用查询端点就是从这里挖出来的）
4. 交叉引用定位共享模块：页面 chunk 里 `i.t(65420)` / `t(66973)` 的模块号，在业务 chunk（通常是 `9025-*.js`/`3561-*.js` 这类共享 chunk）里搜 `65420:function` 定位模块全文，dump 出来看参数结构（page 参数、notificationID 类型等）。
5. 硬编码 key：`grep -ohi "VAPID\|x-api-key\|pusher\|app_key\|firebase\|U2FsdGVkX"` + 长串 base64 上下文截取。

## 坑点
- buildId 会变，别硬编码，从首页 meta/链接里现取。
- API 调用多在共享 chunk 而非页面 chunk；只下页面 chunk 会漏一半端点。
- 模块函数里可能拼接子路径（如 `r="/trade/buy-giftcard-new"` 后再 `r+"/fetch-codes/"+e`），单看一个 concat 会拿错真实路径——提取时把 200 字符上下文一起 dump 复核。
- 生产 API 对错误路径常返回业务级错误（"Trade not found."）而非路由 404，与真实路由存在区分开测。
---
name: emailnator-real-gmail-inbox
description: 当目标站点的注册接口拦一次性邮箱域名（如 RE-1 "The email address is not allowed" 类黑名单），但放行 gmail.com/outlook.com/protonmail.com 等常规域时，用 emailnator.com 的免鉴权 API 生成【真 gmail dot 变体地址】并程序化收件，绕过黑名单完成"注册→邮箱验证→登录"全自动闭环。适用于任何需要可编程收件+常规域邮箱的注册/验证码/密码重置测试场景。
---
# 用 emailnator 真 gmail 变体绕过一次性邮箱黑名单

## 什么时候用
- 目标注册/找回接口有 disposable email 黑名单（域名级拦截，如 prestmit RE-1），但 gmail.com 等常规域放行；
- 需要程序化收验证码/重置邮件，又不想养真邮箱；
- 需要批量生成可收件账号（每个 PUBLIC 信箱 message_limit=10、寿命有限，批量大时轮换新地址）。

## API 全貌（Next.js，免鉴权、无 cookie/CSRF，纯地址即钥匙）
- `POST https://www.emailnator.com/api/generate-email` body `{"ids":[3]}` 
  ids 枚举：domain=1（emailnator 自有域，多数黑名单会拦）、plusGmail=2（+ 别名）、dotGmail=3（点号变体，首选）、googleMail=8（googlemail.com 域）
  → `{"status":"success","email":"aa.nto.nio11.1213@gmail.com","type":"PUBLIC"}`
- `POST /api/message-list` body `{"email":"<addr>","limit":20}` → `{"messages":[{"id","from","subject","timestamp"}],"message_count":N}`（一般 10s 内可达；轮询间隔 ≥10s）
- `GET /api/message/<id>`（id 需 URL encode）→ `{"content":"<完整 HTML>"}`
- `DELETE /api/delete-message/<id>`
- `POST /api/extend-email {"email":"..."}` 实测 404 Address not found（PUBLIC 信箱不可延期，寿命约几十分钟级，用完现生成新地址）
- 前端源码位置：`/_next/static/chunks/*.js` 里 grep `generate-email` 可复核协议

## 标准链路（python + curl_cffi，impersonate=chrome 过 CF）
1. 生成：`POST /api/generate-email {"ids":[3]}` → gmail 地址
2. 注册目标站：username 取 email 本地部去点号；密码/国家/手机按目标格式
3. 轮询 `POST /api/message-list`（每 10s，最多 6-7 分钟）
4. `GET /api/message/<id>` 拿 HTML，提取验证码
5. 提交验证 → 登录 → 拿 token

## 坑点（实测踩过）
- **4 位验证码正则噪声**：邮件 HTML 里 CSS 色值（#4852/#2253/#3869）、图片 URL 中的数字（2023/1581/9607）、版权年份（2024）都会被 `\d{4}` 命中。真码特征：独立 `<td><h1 style="color:#326cf6"> NNNN </h1>` 单元格，取"font-size 小+居中色块"上下文里的那个。
- **代理瞬断/502**：emailnator 偶发 curl(56) Proxy CONNECT aborted 与目标站 502，重试 1-2 次即过，别当成死路。
- **验证码 5 分钟过期**：收到码立刻提交，别先做别的分析。
- **verify-email 限速按邮箱计数**（如 5 次/邮箱），码提取错一次烧一次配额——先肉眼看 HTML 再提交。
- gmail dot 变体不换账号：`a.b.c@gmail.com` 与 `abc@gmail.com` 同一信箱，黑名单按域名匹配拦不住。

## 实战案例
prestmit.io 生产（2026-11）：RE-1 黑名单拦 28+ 一次性域全变体，emailnator dotGmail 一发入魂：register 200（自增 id 105 万级）→ 10s 收码 3935 → verify 200 → login 200 直发 1 年 RS256 JWT，且生产连"新登录位置"OTP 门禁都没有。finding 867 / fact 868。
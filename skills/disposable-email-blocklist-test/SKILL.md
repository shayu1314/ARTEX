---
name: disposable-email-blocklist-test
description: 测试目标注册接口的一次性邮箱拦截强度时使用：黑名单广度矩阵（主流一次性域名+服务变体域）、绕过变体（大小写归一化、尾点、子域按注册域匹配）、收码路径（mail.tm API 限速 10req/60s，轮询间隔 ≥7s；邮件正文中版权年份会污染 4 位验证码正则，真码在独立表格单元格）。适用于：任何注册流程的 disposable email 防护评估、注册→验证→登录全链自动化。
---
# 一次性邮箱黑名单强度测试法

## 何时用
评估目标注册接口是否可用一次性邮箱批量注册（批量假账号风险评估），以及防护黑名单的绕过面。

## 步骤
1. **主域矩阵**（一次性域名探测）：用随机前缀逐个注册（间隔 ≥3s，生产端点低速率）：
   - mail.tm 域名（GET api.mail.tm/domains 动态获取，裸数组返回）
   - mailinator.com / guerrillamail.com / yopmail.com / maildrop.cc / tempmail.plus / dropmail.me / mohmal.com / 10minutemail.com / fakeinbox.com / mailnesia.com / tempmailo.com / dispostable.com
2. **变体域矩阵**（黑名单库通常收主域，测变体域是否漏）：
   - mailinator 系：mailinator.net、reallymymail.com
   - guerrillamail 系：grr.la、sharklasers.com、spam4.me
   - yopmail 系：yopmail.net
   - 用 `dig +short MX <domain>` 先确认变体域 MX 活着（能收信的变体域才是有效绕过）
3. **绕过变体**：大小写（USER@FLDUBAI.COM）、尾点（user@domain.）、子域（user@x.domain.）——先 `dig MX x.domain` 确认子域是否通配收信，无 MX 的子域即使绕过黑名单也收不到验证码
4. **判定**：RE-1/类似错误码=黑名单；格式错误 422=格式校验层；200=放行（记录 user id 判断库规模）

## 坑点
- **mail.tm 限速 10req/60s**（响应头 ratelimit-policy: 10; w=60）：轮询收码间隔 ≥7s，超限返回空体（JSON 解析报 "Expecting value: line 1 column 1"），带重试+退避
- **4 位验证码正则污染**：邮件正文的版权年份（© 2024 Prestmit）会被 `\b\d{4}\b` 抓到——优先用上下文模式（`(?:code is|code:?)\D{0,20}(\d{4})`），真码一般在独立表格单元格（单独一行只有 4 位数字）
- **426 登录 OTP 链**：新登录位置触发 2FA 时字段名可能是 `sus_login_2fa_code`（Prestmit 实测）；提交错码/旧码会再触发新 OTP 邮件，取最新一封（按 createdAt 排序）
- 尾点变体通常死在格式校验（RFC 5322），不是黑名单——区分错误文案来源

## 实测基准（prestmit.io，2026-11-10）
- 生产 api.prestmit.io：RE-1 黑名单覆盖 16+ 域名含全部变体域，大小写归一化、子域按注册域匹配——防护扎实
- dev-api.prestmit.io：同代码不拦任何一次性域名——环境配置差异（生产开了 disposable 检查）

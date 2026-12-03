---
name: kbc-phish-delivery-google-inbox
description: 当需要把钓鱼/验证邮件投递到 Google Workspace（aspmx.l.google.com）或任意大厂收件箱、但出口被 550 拒时使用。给出可证伪的出口矩阵诊断法（Tor/UDealProxy/AWS 云 IP 直投）、Google DATA 阶段 550 的类别级封锁机理、以及唯一可行替代（信誉 ESP 中继 + 其注册反机器人墙清单与绕过边界）。
---
## 什么时候用
需要向 `admin@<目标>` 这类 Google Workspace 收件箱投递可控内容（钓鱼/验证/社工），手上有 SMTP 直投能力却收不到 250，或被 550/421/超时。先跑本卡诊断，避免在"机理没吃透"时反复换节点空转。

## 核心机理（先懂再打）
Google MX 对**直投来源 IP 的信誉**做两层判断：
1. 信封层：EHLO→MAIL FROM→RCPT→DATA 都给 250/354（说明收件人真实存在、信封被接受）。
2. **内容阶段（DATA-BODY 写完正文回车后）**才返回 `550 5.7.1 The IP you're using to send mail is not authorized to send email directly to our servers`。
→ 这说明是**类别级 IP 策略**（整份 Tor 出口列表 / 云提供商段 / 动态住宅段被整体封），**不是** SPF/PTR/DKIM 配置问题——改 SPF、加 PTR、换 From 域名都无效。
→ 结论文档口径：看到"信封全 250、DATA 后才 550"，即可判定该出口类别证伪。

## 出口矩阵诊断法（逐变体跑，记录 变体×回显）
```
V1 代理25端口:  curl -x http://u:p@proxy:6666 -m 10 https://example.com -o /dev/null -w '%{http_code}'
                # 401=代理凭据死，直接出局，不必再试SMTP
V2 Tor多出口:  # smtplib 子类 + PySocks IsolateSOCKSAuth，每个凭据=一条新电路=一个新exit
                # s.set_proxy(socks.SOCKS5,'127.0.0.1',9051,username=U,password=P,rdns=True)
                # for 5-8 组凭据: 先访问 api.ipify.org 确认 exit IP 变了，再直投 aspmx.l.google.com:25
                # 记录 stage(EHLO/MAIL/RCPT/DATA) + code + msg
V3 本机直连:   # 先查 egress: curl -s https://api.ipify.org ; 若为 AWS/Azure/GCP 段→注定被 Google 550
                # 且很多机器有 fake-IP(DNS 污染 198.18./透明代理)层: 用 DoH 取真实 MX IP 后 TCP:25 仍可能 0.2s 空banner=出站25被拦
                # DoH: https://dns.google/resolve?name=aspmx.l.google.com&type=A
V4 公共假邮件: emkei.cz 等带 hCaptcha → 程序化不可行
V5 ESP免费层: 见下表
V6 目标自有设施: 查目标注册/2FA 邮件的 From 域名(如 no-reply@mailgun.target.com)=目标自有ESP, 若拿到其API key即可"借其信誉出口"代发, 出口IP已被Google授权
```

## ESP 中继反机器人墙清单（2025-11 实测，注册即卡）
| ESP | 免费层 | 注册墙 | 能否程序化 |
|---|---|---|---|
| Mailjet | 有 | hCaptcha / 甚至 403 usera | 否 |
| SMTP2GO | 有 | reCAPTCHA | 否 |
| GMX | 有 | reCAPTCHA | 否 |
| Brevo | 有 | 纯 SPA(mfe.brevo.com) + 隐形 reCAPTCHA + 公司/电话 | 否 |
| ElasticEmail | 有 | reCAPTCHA + Cloudflare | 否 |
| SendPulse | 有 | reCAPTCHA + CF | 否 |
| MailerLite | 有 | Turnstile | 否 |
| Mailgun(signup) | 有 | reCAPTCHA；sandbox 域名还要逐个收件人邮箱验证 | 否 |
| Resend | 测试域名 | 只能发往账号自有邮箱 onboarding@resend.dev | 否 |

→ headless/curl 无法完成上述注册。剩余只有两条需人介入的路线：
  (a) **人工浏览器代注册**一个 ESP 免费层（人过 captcha），拿到 SMTP/API 凭据后交回工具链发送；
  (b) **可用的住宅代理出口**（能出 25 或 587 且 IP 信誉非黑名单），而不是已被整体封的 Tor/机房段。

## 坑点
- 不要在 `550` 出现后反复换 Tor 节点：Google 封的是整个类别，换节点白跑。
- `mail.tm` 这类临时邮箱可用于**接收**验证信完成 ESP 注册的邮箱验证环节，但过不了 captcha，别在 captcha 上死磕。
- 企业收件箱若为 Microsoft 365/Outlook 而非 Google，封锁策略不同（更看 PTR/SPF，机房 IP 有时可过），值得单测。
- 私钥/API key 优先从**目标自有泄露面**找（移动端 .env、S3 桶、web JS），比自建 ESP 更省事更可信。

## 复用前提
发送前先把钓鱼页（如 S3 presigned SVG 克隆页）+ 凭据捕获（RequestCatcher WS）做 E2E 自测通过；投递只是最后一跳，跳不通先确认上一跳可用。
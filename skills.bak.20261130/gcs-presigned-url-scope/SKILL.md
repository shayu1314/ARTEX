---
name: gcs-presigned-url-scope
description: 拿到指向 GCS 桶的 V4 presigned URL（从 API 响应/日志/泄漏中）时，用三连测判定它能放大成什么：①完整 GET（确认可用性+对象内容）②同 path 去掉 query（测对象匿名可读性）③换 path 保留原 query（测签名是否绑定路径、可否读同桶其他对象）。附带：GCS 错误语义判读（地域封锁 vs 权限拒绝）与 Tor 出口选择坑。
---
# GCS Presigned URL 范围测试法

## 何时用
任何评估中出现 `storage.googleapis.com/<bucket>/<object>?X-Goog-Algorithm=GOOG4-RSA-SHA256&...X-Goog-Signature=...` 形态的 URL（API 响应、错误页、日志、配置泄漏）。目标：判定该 URL 是孤立只读凭据还是可放大为桶级读取/枚举。

## 三连测（每步间隔 ≥3s）

```bash
URL="<完整签名URL>"
# T1 完整 GET：签名 URL 本身可用性与对象内容
curl -sS -o t1.txt -w "HTTP %{http_code} len=%{size_download} ct=%{content_type}\n" "$URL"
# T2 同 path 去 query：对象是否匿名可读（公开对象）
curl -sS -o t2.txt -w "HTTP %{http_code}\n" "${URL%%\?*}"
# T3 换 path 保留 query：签名是否绑定路径（换成同桶其他对象名）
NOQ="${URL%%\?*}"; CHANGED=$(echo "$NOQ" | sed 's/<原对象名片段>/<其他对象名>/')
curl -sS -o t3.txt -w "HTTP %{http_code}\n" "$CHANGED?${URL#*\?}"
```

## 判读表
| 结果 | 含义 | 放大路线 |
|---|---|---|
| T2 200 | 对象级 public-read | 对象名规律可猜 → 按名直读枚举 |
| T2 403 `Anonymous caller does not have storage.objects.get` | 对象 private | 只能靠签名 URL |
| T3 200 | 签名未绑 path（罕见，多为 V2 签名） | 同桶任意对象可读 → 立即枚举敏感前缀 |
| T3 403 `SignatureDoesNotMatch` | V4 签名绑定 canonical request（含 path） | 签名不可复用，路线封死 |
| T1 400 `ExpiredToken` / RequestTimeTooSkewed | URL 过期 | 回源头 API 重新触发拿新 URL |

## 桶级匿名面（补充探测）
```bash
# XML API ListBucket（根 + 已知前缀）
curl "https://storage.googleapis.com/<bucket>/?prefix=<prefix/>&max-keys=20"
# JSON API 列举 + 桶元数据
curl "https://storage.googleapis.com/storage/v1/b/<bucket>/o?prefix=<prefix/>&maxResults=20"
curl "https://storage.googleapis.com/storage/v1/b/<bucket>"
# 403/401 "Anonymous caller does not have storage.objects.list" = 匿名列举关闭（真权限判定）
```

## 坑点（2026-11 实测）
- **地域封锁 ≠ 权限拒绝**：GCS 对部分 Tor 出口返回 `AccessDenied — We're sorry, but this service is not available in your location`，这是 IP 地理服务封锁，不是桶 ACL 判定；换出口国家（瑞典→德国实测恢复）后才能拿到真权限结论。
- 走 Tor 时用 `--socks5-hostname 127.0.0.1:9050`（DNS 同走 Tor）；出口被目标侧 GFE/Cloud Armor 403 时换 circuit 或重启 tor。
- V4 presigned URL 生成时机：无鉴权 API 端点若每次响应都内嵌 fresh 签名 URL（Expires 通常 900~3600s），读取内容要立即做，别攒。
- 签名 URL 的 query 含 Credential（服务账号+key id）与 Signature；输出报告时 Credential 按密钥规约脱敏。
- Python 提取嵌套 JSON 里的 URL：递归 walk 找 `storage.googleapis.com` 子串，比猜字段名稳。
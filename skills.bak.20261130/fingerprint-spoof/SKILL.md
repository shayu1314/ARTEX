---
name: fingerprint-spoof
description: 用 curl_cffi 伪装浏览器 TLS 指纹（JA3/JA4），绕过目标 WAF 的指纹检测。配合 UDealProxy 使用
whenToUse: 请求被目标 WAF 按指纹拦（403/被识别为机器人）、需要伪装成真实浏览器时
role: worker
enabled: true
---

# 指纹伪装（curl_cffi）

## 什么时候用

请求返回 403 / 被识别为脚本/机器人 / WAF 指纹检测拦截时——用 curl_cffi 伪装成 Chrome/Safari 的 TLS 指纹。

## 用法

```python
from curl_cffi import requests

# 伪装成 Chrome（最常用）
r = requests.get("https://TARGET", impersonate="chrome", timeout=30)

# 走 UDealProxy
proxies = {"http": "http://userId-10091-custom-29296-region-any:2v5rbA@164.90.246.111:6666",
           "https": "http://userId-10091-custom-29296-region-any:2v5rbA@164.90.246.111:6666"}
r = requests.get("https://TARGET", impersonate="chrome", proxies=proxies, timeout=30)

# POST
r = requests.post("https://TARGET/api/x", impersonate="chrome", proxies=proxies,
                  json={"k": "v"}, headers={"User-Agent": "Mozilla/5.0 ..."})

# 其他指纹
impersonate="chrome"       # Chrome
impersonate="safari"       # Safari
impersonate="chrome110"    # 指定版本
impersonate="firefox133"   # Firefox
```

## 可用的 impersonate 值

`chrome`、`safari`、`edge`、`firefox`、`chrome110/116/120/124...`、`safari15_3/17_0...`、`firefox109/117/133...`

## 配合攻击

1. **普通请求被 403** → 用 curl_cffi + impersonate="chrome" 重发
2. **上传被拦**（OpenResty 403）→ curl_cffi 伪装浏览器重传
3. **爬 JS/接口被反爬** → curl_cffi 伪装浏览器
4. **配合 playwright**（有 playwright-cli 技能）→ 完整浏览器指纹

## 注意

- curl_cffi 是 Python 库（已装），在 Bash 里用 `python3 -c` 或写脚本调用
- 伪装指纹 ≠ 万能（目标还可能有 IP 风控，配合 UDealProxy 换 IP）

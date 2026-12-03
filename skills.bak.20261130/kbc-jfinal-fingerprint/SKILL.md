---
name: kbc-jfinal-fingerprint
description: JFinal 应用指纹识别与攻击面测绘：当目标响应体出现 "Powered by JFinal x.x.x" 时，用两种404响应形态(877B jfinal官方页 vs 710B容器Error页)快速区分业务层/容器层、判断是否为纯框架无业务路由，并枚举 druid/actuator/JFinal 路由等组件面。
---
## 何时用
目标任意路径响应体中含 `<b>Powered by JFinal x.x.x</b>`（gitee.com/jfinal/jfinal 链接）。JFinal 是国内常见 Java 轻量 MVC 框架，常配 Druid 连接池、内嵌 Jetty/Undertow。

## 快速指纹
```bash
curl -x "$PROXY" -sk -i https://TARGET/ | head -40
# 看响应头 server / cf-ray(是否 CF 前置) / body 的 Powered by JFinal 版本号
```

## 关键判别：两种 404 形态（决定性指纹）
JFinal 应用返回**两种大小不同的 404**：
- **877B 左右**（含 `<h1>404 Not Found</h1>` + Powered by JFinal 链接）：**无扩展名路径** `/login` `/admin` `/api/x` → 由 **JFinal 业务 handler** 接管，说明框架在跑、但该路由未注册。
- **710B 左右**（`<title>Error</title><body>Not Found`，无 JFinal 字样）：**带扩展名路径** `/index.html` `/.json` `/.action` `/.do` → 由**底层容器(jetty/undertow)静态资源 handler** 接管。
- **68B**：纯容器 handler 兜底（favicon 等）。

用这个差异可判断：目标是否只有 JFinal 空壳（所有业务路由都 404 877B）还是要继续爆破。**爆破时按 size 差分**，877B=未命中路由，非 877B=可能命中。

## 组件面枚举（JFinal 常见搭配）
```bash
for p in /druid/ /druid/index.html /actuator /actuator/health /swagger-ui.html /v2/api-docs \
         /WEB-INF/web.xml /META-INF/MANIFEST.MF /error /500 /favicon.ico /robots.txt; do
  curl -x "$PROXY" -s -o /dev/null -w "$p -> %{http_code}|%{size_download}\n" -k https://TARGET$p
done
```
- Druid 监控台若开：`/druid/index.html` 返回 200 且含 Druid 登录；未开则 404。
- `/WEB-INF/web.xml` 在 JFinal+内嵌容器下通常被安全拦截（size=0 或 404）。

## JFinal 默认路由特征
- Controller 默认走**无扩展名** URL：`/controllerName/methodName`（如 `/user/login`）。
- 也支持配置 `.html` 后缀、`;jsessionid` 路径参数（`/index;.html`）。
- 爆破字典：优先中文业务词 user/system/login/admin/api/pay/wx/weixin/order/goods。

## 坑点
- CF 前置时会注入 `<script>window.__CF$cv$params` 到 404 body，计算 size 时先剥掉 CF 脚本或按固定偏移比。
- CF WAF 对 `?<script>` `?id=1 union select` 返回 403，路径穿越 `..%2f` 返回 400——爆破前先测 WAF 触发串，避免误判 403/400 为真实页面。
- OPTIONS / 经 CF 可能返回 502，不代表源站异常。

## 已知风险面
JFinal 框架自身无直接 RCE，漏洞集中在**业务 Controller**（参数越权/SQL 注入/文件上传）与**搭配组件**（Druid 未授权、Jetty/Undertow 版本 CVE、Shiro 反序列化）。拿到真实业务路由后再逐个测。
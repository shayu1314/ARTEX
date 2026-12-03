---
name: esi-leaked-doc-to-live-api
description: 从泄露文档（swagger/zip/dump）提取出的 API 域名发现线上部署时：① UAT/staging 域的 AWS API Gateway usage plan 常只校验 x-api-key 存在性而非值——用 40 字符假 key（全零）POST 打业务端点，若返回应用层 JSON（500/401）而非网关 403 即穿透网关；② 401 {"error":{"message":"Unauthorized"}} 与 500 {message/error_detail} 是应用层签名；③ ESI-Press EPFS 文件存储部署多实例——每个新发现子域都扫 /ep/epfs/（目录列表无鉴权, x-powered-by: EPFS/1.1 是指纹）；④ JWT jar 反编译看 withIssuer 是否用 token 自身 iss claim（自证=issuer 无约束, 攻击面只剩 secret）
---
## 适用场景
拿到泄露的 swagger/源码包后，将其中的 API server 域名与端点转为活体测试时。

## 步骤
1. **提取**：解析 swagger YAML 的 servers/paths/securitySchemes；grep 泄露物中 `https?://` 提取全部域名（dump SQL 里 `cloud.esi.vn` 这类内嵌域名是高价值）。
2. **存活矩阵**：每域 dig（TUN 环境映射会漂移，直连前重新 dig）+ http/https 双协议 + `/` 根路径，记录 Server/x-amzn-* / x-powered-by 头识别 AWS APIGW/F5/Varnish/Apache。
3. **假 key 穿透**：`curl -X POST https://<uat域>/<端点> -H "x-api-key: 000...0(40位)" -H "Content-Type: application/json" -d '<schema样例>'`。判读：
   - 403 {"error":{"message":"Forbidden"}} = 网关层拒绝（WAF/usage plan 严）
   - 500 {"message":"SQL Error"...} 或 401 {"error":{"message":"Unauthorized"}} = **已穿透网关到达应用层**
   - 403 Missing Authentication Token = APIGW 无该路由（可做路由枚举 oracle）
4. **EPFS 多实例**：对每个新子域 `curl http://<域>/ep/epfs/`，响应带 `x-powered-by: EPFS/1.1` + HTML 目录列表 = 无鉴权文件目录（同一系统在不同域泄露不同文件集）。
5. **JWT 穿透判读**：反编译认证 jar（python 解析 class 常量池 UTF8），查 `JWT.require().withIssuer(...)` 的参数来源——若来自 token 自身 iss claim，则 issuer 无约束，攻击面收敛为 secret 本身；Authorization 头格式 `bearer <token>`（大小写不敏感）。

## 坑点
- TUN 通道 ~50% 抖动：所有探测必须 3-6 次重试循环，code=000 不算响应差异
- UAT 后端 DB 可能宕（MySQL CommunicationsException）——此时 SQLi 无 oracle，如实记"无法判定"别硬报
- v1 与 v2 端点在同一域上部署子集不同，逐一探（403 Missing Authentication Token=未部署）
- AWS APIGW 的 403 body 长度可作域间对照（23B 标准拒绝/37B 自定义 auth 层/56B 其它）
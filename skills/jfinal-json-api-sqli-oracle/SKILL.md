---
name: jfinal-json-api-sqli-oracle
description: 对 JFinal/Java 纯 JSON API（如 /api/* 会议后端）测参数 SQL 注入时使用：①先发 form/非 JSON body 看 500 异常是否外显——外显即获得"异常可见性 oracle"；②再用 UNION 列数错配/引号断裂等必然抛 SQL 异常的形态打 JSON 路径，零 500 即证明参数化绑定，无需盲目堆 payload；③时间盲注在延迟噪声大的节点（0.5~10s 波动）不可靠，须 SLEEP≥15 或改布尔/报错型。何时用：任何 Java/JFinal 系 JSON API 的注入判定、收口报告撰写。
---
# JFinal JSON API 注入判定三步法（负向对照 oracle）

## 背景
Java 后端常见两种死法：错误被 try/catch 收敛成固定文案（无 oracle），或异常原文外显（有 oracle）。先搞清楚属于哪种，注入测试的判据设计完全不同。

## 步骤

### 1. 探异常可见性（1-2 发）
发一个 Content-Type 与实际 body 不匹配的请求（JSON API 传 form-urlencoded body）：
```bash
curl -s -X POST <target>/api/xxx -H "Content-Type: application/x-www-form-urlencoded" \
  --data "username=1'&password=x" -H "X-Forwarded-For: <随机>"
```
- 返回 500 + "syntax error, pos N, line M, column K"（fastjson 在 `=`/pos 8 处解析失败）→ 异常外显，oracle 成立。
- 返回与基线相同 → 异常被收敛，改用布尔差分判据。

### 2. 用 oracle 做参数化判定（负向对照）
选必然在拼接实现下抛 SQL 异常的形态打正常 JSON 路径：
- `x' UNION SELECT 1#`（列数错配 → MySQL "used SELECT statements have a different number of columns"）
- `3602979'`（朴素拼接下引号串溢出破坏语法）
全部返回与基线逐字节相同的 400/404 文案、零 500 → 参数化绑定实锤（#para / PreparedStatement）。
注意：`'`（单引号）在拼接下若无转义会破坏语法，但 MySQL `''` 双写转义形态下可能不报错——不要只靠它下结论，必须配合 UNION 列数错配。

### 3. 时间盲注阈值
- 目标节点延迟噪声先测：连发 3 个良性 payload 看波动带（如 0.5~10s）。
- SLEEP 值必须显著大于噪声上界（≥15s），且每形态≥2 发、两次都超阈才算命中；单发延迟一律按噪声处理。

## 实测样本（可对照）
- JFinal 会议后端 /api/user/login：form body → 500 "登录异常: syntax error, pos 8, line 1, column 9<原始body回显>"；JSON 路径 30+ 形态（引号/布尔/恒真×6/UNION/ORDER BY/反引号/双引号/注释内联）全 61B 同构 → 参数化收口。
- 附带产出：非 JSON body 500+原始 body 回显本身是低危信息泄露 finding；类型混淆（数组/数字/缺失字段）测参数处理分支是否干净。

## 坑点
- openresty 节点偶发"连接无响应关闭"（curl exit 52）是瞬断不是拦截：重发即恢复，别误判成 WAF。
- JFinal Long 型参数前置解析报错原文固定为 "Can not parse the parameter ... to Long value."，数值型参数用引号测试无意义（死在解析层）。
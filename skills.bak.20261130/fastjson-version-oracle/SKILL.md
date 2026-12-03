---
name: fastjson-version-oracle
description: 把线上 fastjson1（autoType off）版本钉到具体小版本的错误消息 oracle 方法。适用场景：目标 JSON 错误消息回显到响应（如 登录异常: <exception message>）、已知 ≥1.2.4x，需要精确小版本。核心思路：下载 1.2.24-1.2.84 全版本 jar（repo1.maven.org），本地 JDK 17 跑同 payload 矩阵建错误消息分代表，再对目标打少量判别 payload diff。
---
# fastjson 版本钉死（错误消息分代 oracle）

## 何时用
目标把 fastjson JSONException message 回显到响应体，autoType off，需要精确到小版本（如判定 1.2.47 缓存绕过、1.2.68 expectClass、1.2.83 gadget-free RCE 是否适用）。

## 步骤
1. `for v in $(seq 24 62) 66..84; curl -o jars/fastjson-1.2.$v.jar https://repo1.maven.org/maven2/com/alibaba/fastjson/1.2.$v/fastjson-1.2.$v.jar`（注意 1.2.63/64/65/82 不存在于 maven）。
2. 写 harness 模拟应用解析：`JSONObject o = JSON.parseObject(body); o.getString("username")`（模拟应用对 null 取字段触发 NPE → 响应 message 为 null 的现象）。
3. 每 payload 独立 JVM 跑全版本（避免 mappings 缓存串味），TSV 存结果，python 按相邻版本分组找边界。

## 实测分代表（JDK 17，2026-11）
- malformed `{"username":`：≤1.2.48 `syntax error, pos N, json : <body>`；1.2.49-51 `pos 0, line 1, column 1<body>`；≥1.2.52 `pos N, line 1, column N+1<body>`（pos=错误位置=body长度）
- `{"@type":"java.lang.Class","val":"<存在类>"}` → `can not cast to JSONObject.` 始于 1.2.34；≤1.2.33 裸 ClassCastException
- `{"@type":"java.lang.Integer","val":"abc"}`：1.2.35- 报 `parseInt error, field : null`；≥1.2.55 报裸 `parseInt error`
- `{"a":NaN}` 自 1.2.40 被接受；`{"username":+1}` 自 1.2.30 被接受
- `autoType is not support. <类名>`（带类名）1.2.25-1.2.84 全程一致；1.2.24 无 autoType 检查（报 create instance error）
- val=不存在类 → 所有版本 loadClass 吞 CNFE 返回 null → parseObject 返回 null → 应用层 NPE（message=null）

## 坑点
- `{"@type":"java.lang.Class","val":"com.sun.org.apache.bcel.internal.util.ClassLoader"}` 返回 null 消息 ≠ fastjson 分支：该类 JDK 8u251 起被移除，是 JDK 指纹（服务器 JDK≥8u251 ⟹ BCEL 链死）。
- 目标被并行任务打 429 时：固定出口（TUN）按 IP 限速，换轮换代理或姊妹域（同后端）打。
- 服务器端 JDK 与本地不同会影响 class-not-found 象（类存在性 JDK 相关），纯语法/格式类探针不受影响。
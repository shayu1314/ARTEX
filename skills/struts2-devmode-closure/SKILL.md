---
name: struts2-devmode-closure
description: 何时用：任何已确认/疑似 Struts2 的目标（响应栈、错误页、struts-default 包名等证据），需要判定 struts.devMode 是否开启、DebuggingInterceptor 的 OGNL 控制台（console/xml/browser 三模式）是否可交互。方法：①先抓无参 baseline（保存 body+md5）；②带 debug=console / debug=xml / debug=browser 逐个 GET；③判据三重：A) 若 devMode=true，console 分支在 invocation.invoke() 前短路——栈中不再出现 action 执行帧；B) xml 模式应返回 text/xml 的 debug 文档而非原业务响应；C) 响应与 baseline 逐字节比对（md5 相同=透传=devMode 关闭）；④再用 POST ?debug=console + expression=555*666（应回显 369630）与 POST body debug=console 变体做双保险；⑤全灭即封死该入口。坑点：①JDK 反射 inflation 会导致"同一 URL 不同时间"响应字节漂移（NativeMethodAccessorImpl 冷路径 vs GeneratedMethodAccessorN 膨胀路径，大小差可达 78B），必须同批内取 baseline 对照，禁止跨批比大小；②代理/网络瞬断（code=000/502）需带 5 次重试循环；③双面/双部署目标（如 nginx 反代 vs 直连端口 vs 独立 80 实例）要每面各测——独立 JVM 的 devMode 配置可能不同。
---
# Struts2 devMode DebuggingInterceptor 控制台入口判别与封口

## 前提
- 目标栈可见 DebuggingInterceptor（500 异常页栈帧 org.apache.struts2.interceptor.debugging.DebuggingInterceptor.intercept 即在链上）。
- 若 devMode=true：console 模式返回 'OGNL Debugging Console' HTML（含 expression 输入框/Evaluate）、xml 模式返回 text/xml debug 文档、browser 模式返回值栈/会话 XML——均可在 action 执行前短路，栈中无 action 执行帧。
- 若 devMode=false：intercept() 第一行 !devMode → invocation.invoke()，debug 参数零效果，响应与无参 baseline 逐字节一致。

## 步骤
1. baseline：`curl -x PROXY -s -o base.body -D base.hdr -w "%{http_code} %{size_download}" "https://T/action.action"`，记录 md5。
2. 三模式 GET：`?debug=console`、`?debug=xml`、`?debug=browser` 各一次，保存 body 记 md5。
3. 判定：md5 与 baseline 相同 + content-type 仍 text/html + 无 'OGNL Debugging Console' → 透传=devMode 关。
4. 双保险 POST：`POST action.action?debug=console -d "expression=555*666"`（回显 369630=可求值）；`POST body debug=console&expression=555*666`；`_debug=console` 变体。
5. 多面覆盖：反代域名面、直连端口面、独立 80 部署面各跑一遍（独立 JVM devMode 可能不同）。
6. 全灭→fact 封口：记录 状态码×大小×md5×是否含 DebuggingInterceptor 栈帧，注明"debug 参数对目标无任何可观测影响"。

## 命中时（devMode=true）的利用链
1. `expression=555*666` 确认求值 → 2. 读容器/值栈（#context、com.opensymphony.xwork2.ActionContext.container）→ 3. 注意 2.5.13+ OGNL 沙箱（excluded classes 含 Runtime/ProcessBuilder）可能仍在——栈里出现 invokeMethodInsideSandbox 即沙箱开，devMode 不豁免；可用沙箱内允许的类（File 读、ClassResource）先做信息收集。

## 坑点
- 反射 inflation 批间字节漂移：同批对照，禁跨批比大小。
- 代理瞬断 000/502：reqr() 重试函数循环 5 次。
- 判据最硬的一条：栈里是否仍有 action 执行帧（NPE 等）——有=透传=devMode 关。
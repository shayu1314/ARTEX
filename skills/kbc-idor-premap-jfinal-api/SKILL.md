---
name: kbc-idor-premap-jfinal-api
description: 针对「所有请求都死在鉴权拦截层」的 JFinal/Spring 型 JSON API（如 401 模板吞掉一切参数形态），在拿不到有效凭证时先做 IDOR/BOLA 预测绘：用假 Bearer JWT + 他人用户标识参数矩阵（query/body/header/cookie/urlPara × GET/POST × 50 字段名 × 嵌套/HPP/畸形 JSON）判定「鉴权是否先于参数解析」，并把拿到 token 后的一键测试脚本先写好——token 一到手 30 秒出 IDOR 结论。适用于任何暴露 profile/update 类端点且 401 模板统一的目标。
---
## 何时用
目标 API 有 login/profile/updatePassword 类端点，无 token 时所有带参请求统一返回 401 模板（如 JFinal 风格 `{"code":401,"message":"Token 无效或已过期"}`）。想在拿到凭证前把「行级授权（IDOR/BOLA）面」测绘成可判定、可一键续测的形态。

## 步骤
1. **两基线**：① 不带 Authorization → 记录「未提供 Token」签名（如 58B）；② 带假三段 JWT → 记录「Token 无效」签名（如 61B）。后续一切响应只跟这两个比对。
2. **参数矩阵**（假 token 下全跑）：
   - 位置：query、POST body(JSON)、header(X-User-Id/X-Uid)、Cookie(userId/uid)、urlPara(/api/user/profile/1)
   - 形态：嵌套 `{"user":{"id":1}}`、JSON 重复键、query 双值 HPP、畸形 JSON、form-urlencoded、空体
   - 字段名扫描（他人标识）：username/userName/account/loginName/name/nickname/mobile/phone/tel/email/userId/user_id/uid/id/target*/other*/owner*/belong*/member*/staff*/empId/cid/tid/pk/key/ref*/uuid/gid/no/code/userCode/cardNo/qq/wx/wechat/tg/telegram + snake_case 变体，单字段投值 "admin"
3. **判定**：
   - 全部收敛两基线 → 鉴权严格先于参数解析（记录 fact：该面无凭证不可达，非“行级校验存在”的证明）
   - 出现 400 参数错误/解析错误/Content-Length 偏离 → **穿透鉴权进业务逻辑**，立即深挖（可能是方法/形态级鉴权缺口）
4. **一键续测脚本**（核心产出）：写 `idor_ready.sh`，吃 `TOKEN` 环境变量，跑“镜像他人”矩阵（admin/xdadmin/id=1..1001 × GET/POST/query/urlPara/header/cookie）+ updatePassword 行级探针（只对**自造不存在用户名**如 victim_probe_xyz，避免误改真实他人密码）。token 一到手 30 秒出结论。
5. **判定口径**：profile 返回 200 且 data 含非自身用户数据 = IDOR；updatePassword 返回成功文案 = 身份取自 body = 直接接管。

## 坑点
- 代理通道会出 000/空体（连接失败），别当成目标响应——重试 3-5 次或与基线签名比对过滤。
- updatePassword 行级测试绝不拿真实他人用户名当靶，用自造探针名，命中“密码修改走 body 身份”的信号后再由人工决策。
- 假 JWT 用三段结构（哪怕签名乱写），与“Bearer 乱字符串”可能走不同校验分支，基线要分开记。
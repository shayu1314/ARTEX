---
name: kbc-joinrequest-rid-live-oracle
description: 目标系统满足「①业务主键为小顺序数字 ②存在无鉴权状态查询端点 ③某状态（如 approved）在响应中回吐凭据/token」三点时套用：bisect 前沿上界→前沿探针搭便车捕获他人 waiting→approved 实时转换→凭 requestId 提取活会议 zegoToken 的完整手法，含节流/随机 XFF/复现重签/活性直证/退出逻辑坑点。适用于乐会议及一切顺序小 ID+状态机回吐凭据的系统。
---
# 何时用
目标满足三点即套用：①业务对象主键是小顺序数字（Long，可穷举）；②存在无鉴权状态查询端点（如 GET /api/xxx/status?id=N）；③对象某些状态（如 approved）响应里回吐凭据（token/房间号/身份）。历史段扫描只会拿终态/过期数据，要拿【可用凭据】必须走实时前沿搭便车。

# 五步手法
1. **锚定前沿上界**：bisect 探存在性（404/"找不到"=不存在，其他=存在）：从最近已知上界 lo 起步，lo+100、×2 扩展找 hi 不存在，再二分。约 log2(N) 次请求定位当前最大 ID。两个枚举面（业务码 meetingCode 8 位 == zego_room_id；内部主键 meetingId 7 位）要分开锚定。
2. **前沿探针循环**：每轮 GET status?requestId=前沿+1（每 10 轮探 +2 防空洞）；新 ID 出现即抓全量响应落盘存证。**只探前沿、不回扫历史终态段**（历史段=海量无效请求且只有过期数据）。
3. **状态机捕获**：waiting/pending 态通常无凭据（只回 expireTime/requestId/ageSeconds/status）→ 加入 watchlist 周期复查等转换；approved 态回吐 zegoToken/zegoRoomId/zegoUserId/role/会议元数据（host_user_id、topic、meeting_code、status）。watchlist 复查周期要 < TTL/3（本例申请 TTL≈5 分钟）。
4. **复现与活性直证（命中必做）**：同 ID 间隔 ≥4s 复取两次，token 互异=服务端为查询者**实时重签**（非静态残留，证据等级更高）；再用会议活性端点（GET /api/meeting/status?meetingId=N）证 {"ended":false,"status":1}，确认窃得凭据指向**进行中的房间**——这是「活会议全链旁路」区别于历史终态泄露的关键证据。
5. **工程细节**：直连干净明文 HTTP 节点（JS-challenge WAF 节点 HTTP 456 跳过）；每请求随机伪造 X-Forwarded-For 破节点级 429；≥3.2s/请求节流；代理池 401 死时直连即可。

# 坑点
- waiting/expired/rejected 态不回吐凭据，别在历史段浪费轮次；泄露窗口=approved 态（活会议实时场景）。
- 申请类对象 TTL 约 5 分钟（expireTime 即时返回），长 watch 循环会在对象过期后才转一轮。
- 业务码 ≠ 内部主键（本例 meetingCode 98569407 ≠ meetingId 1086611），两个枚举面独立，扫描段不要混淆。
- 命中至少复测 2 次（重签互异+活性复查）才可落 finding；token 原文一律 [REDACTED] 入库，只留头 16-40 字符+长度。
- 退出逻辑 bug 教训：前沿命中与 watchlist 命中**都要**刷新 last_hit 时间戳，否则「命中后 N 分钟收」的收尾条件会因初值 0 立即触发误收。
- 顺扫最新段（如 1086000..1086600+）找活会议比回扫老段产出高得多；上界 bisect 每 8 分钟刷新一次即可捕获新开会议。
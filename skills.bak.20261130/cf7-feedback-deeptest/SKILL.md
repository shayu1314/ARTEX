---
name: cf7-feedback-deeptest
description: 对 WordPress Contact Form 7 站点做表单深测时用：摸清 feedback 端点提交语义、头注入/文件滥用/HTML 注入/畸形字段的完整测试矩阵，以及如何区分 permission_callback 与 callback 内权限检查的 400 假象。适用于 CF7 5.x-6.x REST 端点深测。
---
# CF7 REST feedback 深测套路

## 何时用
拿到 WordPress + Contact Form 7 站点，要对表单提交端点（/wp-json/contact-form-7/v1/contact-forms/{id}/feedback）做邮件头注入/文件滥用/HTML 注入/畸形字段深测时。

## 前置：摸表单结构
1. 从含表单的页面 HTML 提取（grep `wpcf7-f{id}`）——GET /wp-json/contact-form-7/v1/contact-forms/{id} 通常 403 拿不到
2. 提取五件套隐藏字段：`_wpcf7` / `_wpcf7_version` / `_wpcf7_locale` / `_wpcf7_unit_tag`（格式 wpcf7-f{id}-p{post}-o{n}）/ `_wpcf7_container_post`，外加 `_wpcf7_posted_data_hash`（可为空）

## 关键坑点
- **feedback 只收 multipart/form-data**：urlencoded 一律 415 wpcf7_unsupported_media_type
- **unit_tag 仅校验格式不校验 ID 绑定**：伪造 wpcf7-f999-p999-o1 也能过
- **posted_data_hash 非防重放 barrier**：任意 32hex 或空值均可 mail_sent

## 响应语义 oracle
- `status: mail_sent` = 邮件真实投递（载荷进入邮件管道）
- `status: mail_failed` = SMTP 层失败（头注入产生非法头时的间接 oracle）
- `status: validation_failed` + invalid_fields = 字段校验精确拒绝点

## 测试矩阵（每项一个变体，间隔 ≥1s）
1. **头注入**：email 字段（唯一可能进 header 的字段）打 CRLF 原始字节 / %0d%0a / %250d%250a 双重编码 / 单 LF / 完整头块。CF7 6.x email 校验器拒收 CRLF → validation_failed "Please enter an email address" 即封闭
2. **文件滥用**：额外文件 part（filename=../evil.php、evil.php.jpg 双扩展名、Content-Type: application/x-php）、把已定义字段（如 card/email）文件化。表单无文件字段时 CF7 静默忽略（mail_sent 无 invalid_fields）即无上传面
3. **HTML 注入**：usermessage 带 `<script>` / `<img onerror>` / `<form action>`——mail_sent 只证明载荷进邮件正文，正文转义形态（plain/html、escape 与否）从响应不可观测，标 inferred 交人工确认
4. **畸形**：email 字段数组（两个同名 part）、NULL 字节、超长（触发表单 maxlength）、版本篡改——全程关注是否出 500/栈泄露

## 表单 ID 枚举
feedback 与 /refill 双端点对 ID 1..N 探测：404 wpcf7_not_found = 无此表单；refill 200 [] = 表单存在且无 quiz/acceptance 字段（refill 匿名可用是正常设计）。

## WP REST 权限判别坑（同场景通用）
空 body 返回 400 rest_missing_callback_param **不代表权限已通过**：很多插件（elementor-one plugins 等）permission_callback 恒真、真实权限检查在 callback 内部（current_user_can）。补全参数后再看：401 = 封闭；200 = 真命中。slug 的 enum 报错会白送插件操作白名单清单（信息泄露点）。

---
name: multipart-mime-bypass
description: 何时用：目标站有文件上传端点且疑似有 MIME 白名单过滤（返回 "No file uploaded"/400）时。prestmit.org POST /api/v1/uploads 实测：multer/类 multer 中间件只校验 multipart file part 声明的 Content-Type（image/png、image/jpeg 白名单），文件扩展名与文件内容（magic bytes）完全不校验。手法：curl -F "file=@payload.svg;type=image/png;filename=x.svg" 即可把任意内容+任意扩展名（.php/.phtml/.svg/.html/.shtml）落桶。要点：①声明 type=image/png 是唯一过滤层，改声明即可过；②filename 的 ../ 路径穿越会被清洗（仅留尾段）；③S3 类落点对象 Content-Type 统一 application/octet-stream（服务端不透传 part Content-Type），SVG/HTML 浏览器直开不渲染、PHP 无解析环境，webshell 需找有解析能力的落点前端；④先跑 png 正常对照三发（png/恶意 mime/恶意 mime+扩展名）分清过滤维度。
---
## multipart MIME-only 过滤绕过（实测 prestmit.org /api/v1/uploads）

### 判定
对上传端点做三发对照：
```bash
curl -X POST $URL/up -F "file=@test.png;type=image/png" -F "file=@evil.svg;type=image/svg+xml" -F "file=@evil.svg;type=image/png;filename=x.svg"
```
- 正常 png 200、恶意 mime 400、恶意 mime 改 png 声明 200 → MIME-only 过滤坐实（扩展名/内容不校验）
- 若改声明仍 400 → 存在 magic bytes/扩展名校验，换 polyglot（PNG magic 前缀+payload）

### 利用要点
1. 声明 `type=image/png`（或 image/jpeg）上传任意内容；扩展名 filename 参数原样保留
2. filename 带 `../` 被清洗，仅留尾段（multer 处理），无需穿越
3. 落 S3/DO Spaces 桶的对象 Content-Type 为 application/octet-stream（服务端未透传），浏览器直开 SVG/HTML 不渲染执行——webshell 需找该桶有解析能力的渲染前端（同域 nginx、绑定的 CDN 域）
4. 响应 result.imageUrl 即对象 URL，若桶匿名 GetObject 开放（配合 ?list-type=2 判定），立即 GET 回读验证内容逐字节保留

### 坑点
- image/webp 常在白名单外（png/jpeg 通过、webp 拒）
- mime 过滤与鉴权层独立：无鉴权端点仍会拒非法 mime，有鉴权端点 mime 合法仍 401——两维度分开测
- multipart 的 `;filename=` 在 curl -F 中置于 type 之后：`-F "file=@f;type=image/png;filename=x.svg"`
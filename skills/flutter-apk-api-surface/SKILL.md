---
name: flutter-apk-api-surface
description: 当需要判定一个 Flutter 应用的客户端功能边界（是否有管理端/隐藏端点/硬编码 base URL 池/邀请码开通逻辑）时使用：从 APK 的 libapp.so 提取 strings，重建客户端调用的 API 端点全集与备用节点池，用"客户端不调用的端点=非客户端功能"来定位管理面缺口。适用于：找管理后台入口、确认备用节点清单、验证客户端是否含 admin/inviteCode 逻辑。
---
# Flutter APK 客户端 API 面提取法（libapp.so strings 重建）

## 何时用
- 目标是 Flutter App + 后端 API 的组合，需要回答"客户端到底调用哪些端点"来反推功能边界（管理端是否在 App 内、有没有隐藏端点）。
- 需要完整备用节点/域名池（多活架构的 base URL 常量全部在字符串池里）。
- 需要验证 inviteCode/开通/admin 等逻辑是否存在于客户端。

## 步骤
1. 解包：`unzip -o app.apk -d apk_unpacked`，业务逻辑在 `lib/arm64-v8a/libapp.so`（Dart AOT）。
2. 提取字符串：`strings -n 6 lib/arm64-v8a/libapp.so > libapp_strings.txt`。
3. API 端点全集：`grep -oE '/api/[a-zA-Z0-9/_-]+' libapp_strings.txt | sort -u`。
   ⚠️ 坑：Dart 源码文件路径（如 `package:xxx/api/api_service.dart`）会被同一正则截出 `/api/api_service` 这类假端点——凡能匹配到 `xxx.dart` 后缀或附近有 `package:` 行的都是文件路径，不是真实端点。判别法：看该行的上下文 `grep -n` ±4 行。
4. base URL 池：`grep -oE 'https?://[a-zA-Z0-9._/-]+' libapp_strings.txt | sort -u`，过滤掉 Flutter 框架文档 URL（api.flutter.dev、docs.google.com 等），剩下的就是业务备用节点池。
5. 关键词判定：`grep -i -n "admin\|invite\|baseurl\|api_base"`；中文文案用 Python 正则 `(?:[\xe4-\xe9][\x80-\xbf][\x80-\xbf])+` 直接扫二进制。
   ⚠️ 坑：Dart AOT 符号表会产生大量"恰好构成 UTF-8 三字节序列"的伪中文串（如"乕乕伱乤仑"），真实 UI 文案若被混淆/压缩可能提不出来——中文零命中不等于无文案，只说明无明文。
6. 配置 key：`api_base_url` 这类字符串是 SharedPreferences key，配合 `api_endpoint_resolver.dart` 类名可确认"多节点动态切换"机制。

## 判定逻辑（本次实证）
- 客户端端点全集里没有 /api/admin/*、没有 register → App 是纯用户端，管理功能不在 App 内。
- base URL 池里没有 admin./manage./console. 前缀域名 → 客户端视角不存在管理端子域。
- inviteCode/admin 关键词零命中 → 开通/邀请逻辑不在客户端（走线下或服务端内部）。
- 结论写法：允许面内不存在独立管理端入口；管理面只可能在 Web 静态路径（根级 /admin 等）或完全线下。

## 坑点汇总
- classes*.dex 里通常只有 Zego/permission 等框架 URL，业务 URL 全在 libapp.so。
- AndroidManifest.xml 是二进制 XML，`strings` 可能提不出 scheme，用 Python 正则扫可读片段。
- 备用节点池域名 DNS 可能映射存在但服务未起（HTTP 000），探活用 `/api/health`，节奏 ≥3s。
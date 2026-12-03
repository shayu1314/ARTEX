---
name: attack-chain-arsenal
description: 攻击链武器库速查：PHP 反序列化(phpggc)、中间件漏洞(exphub)、Redis/MySQL 提权、CVE PoC(exploit-index)。打对应目标前先查这里的现成 exploit
whenToUse: 打 PHP 站(反序列化)、中间件(Weblogic/Tomcat/JBoss)、数据库(Redis/MySQL 未授权提权)、已知 CVE 时
role: worker
enabled: true
---

# 攻击链武器库（速查）

## 仓库位置
`/Users/robot/Documents/artex-src/redteam/toolkit/github-tools/`

## 各仓库用途

| 仓库 | 用途 | 怎么用 |
|---|---|---|
| **phpggc** | PHP 反序列化 gadget 链（ThinkPHP/Laravel/Yii 等） | `php phpggc/phpggc <gadget> <func> <cmd>` 生成 payload |
| **exphub** | Weblogic/Struts2/Tomcat/Nexus/Solr/JBoss 漏洞利用脚本 | `ls exphub/` 找对应 CVE，`python3 exphub/xxx.py -u TARGET` |
| **redis-rogue-server** | Redis(<=5.0.5) 未授权 RCE | 编译 `redis-rogue-server` 恶意模块，主从复制打 RCE |
| **mysql-udf-exploitation** | MySQL UDF 提权 RCE | 有 MySQL 权限时编译恶意 UDF .so 提权 |
| **exploit-index** | CVE PoC 索引（海量 CVE exploit） | `grep -ri "关键字" exploit-index/` 找现成 PoC |

## 使用规则

1. **打 PHP 站**（反序列化/SQLi 无果时）→ 用 phpggc 生成 gadget 链
2. **打中间件**（Weblogic/Tomcat/JBoss 指纹）→ 用 exphub 的现成 exploit
3. **打数据库**（Redis 6379/MySQL 3306 未授权）→ redis-rogue-server / mysql-udf
4. **找已知 CVE PoC** → grep exploit-index（海量 PoC 索引）

## 典型攻击链

```
指纹识别（whatweb/httpx）→ 命中中间件/PHP/数据库
  ↓
查对应仓库（phpggc/exphub/redis-rogue/exploit-index）
  ↓
拿现成 exploit 打 → RCE/提权
```

## 注意
- 这些是现成 exploit 库，先查再自己写（省时间）
- 用完的记录到 finding（落库）

---
name: github-arsenal
description: GitHub 拉了 22 个专业仓库（6 知识库 + 16 工具）。知识类可直接读，工具类需要按各自 README 装依赖。路径：kb/github-knowledge/ 和 redteam/toolkit/github-tools/
whenToUse: 需要查 Web 漏洞 payload 大全、API 检查清单、AD 攻击/移动安全知识、或使用 ysoserial/impacket/pwntools/evilginx2 等专业工具时
role: worker
enabled: true
---

# GitHub 专业武器库（22 个）

## 📚 知识类（直接读，不用装依赖）

位置：`/Users/robot/Documents/artex-src/kb/github-knowledge/`

| 目录 | 内容 | 怎么用 |
|---|---|---|
| **PayloadsAllTheThings** | **Web 漏洞 payload 大全**（SQLi/XSS/SSRF/XXE/上传/命令注入…） | `grep -r "关键词" PayloadsAllTheThings/` 直接查 payload |
| **API-Security-Checklist** | API 安全检查清单 | 读 README 当"API 漏洞检查表" |
| **Active-Directory-Exploitation-Cheat-Sheet** | AD 攻击速查 | 打内网/域时读 |
| **InternalAllTheThings** | AD/内网速查 | 内网渗透 |
| **mastg** | OWASP 移动测试指南 | 打 APP 时读 |
| **ctf-skills** | Agent CTF 技能（web/binary/...） | 可能直接兼容 skill 格式 |

## 🔧 工具类（需按 README 装依赖）

位置：`/Users/robot/Documents/artex-src/redteam/toolkit/github-tools/`

| 工具 | 用途 | 启动方式 |
|---|---|---|
| **ysoserial** | Java 反序列化 | `java -jar ysoserial/ysoserial-all.jar [payload] '[cmd]'` |
| **impacket** | AD/网络协议 | `pip install impacket` 后 `impacket-*` 命令 |
| **pwntools** | 二进制/CTF | `pip install pwntools` |
| **ROPgadget** | ROP 搜索 | `pip install ROPgadget` 后 `ROPgadget --binary` |
| **gef** | GDB 增强 | `. ~/gef/gef.py`（gdb 里 source） |
| **evilginx2** | 钓鱼框架 | `go build` 后跑 |
| **wifiphisher** | 钓鱼 AP | `pip install wifiphisher` |
| **pacu** | AWS 攻击 | `python3 pacu.py` |
| **scoutsuite** | 多云审计 | `pip install scoutsuite` |
| **androguard** | Android 逆向 | `pip install androguard` |
| **mobsf** | 移动安全框架 | Docker 或 `pip install mobsf` |
| **objection** | Frida 运行时 | `pip install objection` |
| **bloodhound** | AD 路径分析 | 需 Java + Neo4j |
| **UploadRanger** | 上传绕过 263 技巧 | `bash UploadRanger.sh` |
| **CloudScraper** | 云存储枚举 | `python3 CloudScraper.py -u URL -d 2` |
| **CloudPeler** | 绕 CF 找源站 | `php crimeflare.php DOMAIN` |
| **pwndoc** | 报告生成器 | Docker |

## 最高频用法

```bash
# 1. 查 Web payload（最常用）
grep -ri "ssrf bypass" /Users/robot/Documents/artex-src/kb/github-knowledge/PayloadsAllTheThings/ | head

# 2. Java 反序列化
java -jar /Users/robot/Documents/artex-src/redteam/toolkit/github-tools/ysoserial/ysoserial-all.jar CommonsCollections6 'id' 

# 3. 云存储枚举
python3 /Users/robot/Documents/artex-src/redteam/toolkit/github-tools/CloudScraper/CloudScraper.py -u https://TARGET -d 2

# 4. AD 攻击（参考速查表）
less /Users/robot/Documents/artex-src/kb/github-knowledge/Active-Directory-Exploitation-Cheat-Sheet/README.md
```

## 注意

- 工具类大部分需要额外装依赖（pip/go build），**知识类直接读最省事**
- PayloadsAllTheThings 是"Web 漏洞弹药库"——打 Web 时先 grep 它，比翻知识库快

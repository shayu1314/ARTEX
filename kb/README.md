# 知识库（吸收自 TGSEC-Qtzuu）

本目录是 **TGSEC 社区专属版** 内置的安全知识语料，吸收自上游仓库：

- 来源：`https://github.com/lanyz1/TGSEC-Qtzuu`
- 拉取时间：2026-10-12（`--depth 1`，含 30 个攻击面域 / 23,243 个文件 / 约 150 MB）
- 组织方式：按攻击面分域（`domains/<面>/`），每域含 `README.md` 索引、`case-lessons/` 实战课、`playbook-6000/`、`hunter-6000/`、`src-methods/` 等
- 携带内容：`domains/`、`.claude/skills/`（15 册技能：cdn-origin-tracing · reverse-skill · pentest-execution · 0day-exploit-library · gambling-platform-pentest · web-sec · hack-skills …）、`scripts/`、`docs/`、`ai-config/`、`case/`
- 版本与版权：**归上游作者 TGSEC 社区 / @TGSEC-Qtzuu 所有**；本工具只做**挂载与检索层**（路由 JSON、检索脚本、两册 ARTEX 技能、两个自定义工具）

## 工具侧接口

| 接口 | 位置 |
| --- | --- |
| ARTEX 技能 | `skills/tgsec-kb/`（路由与检索）· `skills/tgsec-offensive/`（工具台：手法分册 / 脚本 / payload / 字典 / 案件账本） |
| 路由表（机器可读） | `skills/tgsec-kb/routing.json`（55 条：来自 ROUTING.md 关键词表 + 15 册自带技能） |
| 检索脚本 | `python skills/tgsec-kb/scripts/kb_search.py --route "任务原话"` / `--search 关键词` / `--read 相对路径` / `--stats` |
| 自定义工具 | `tgsec_kb`（route/search/read/stats）· `tgsec_case_ledger`（假设→证据→结论） |
| 注册脚本 | `scripts/register-kb-tools.ps1`（幂等，存在则更新） |
| 联调脚本 | `python scripts/test-kb-tools.py`（直连 API，输出 UTF-8 联调报告） |

## 更新知识库

```powershell
# 1) 拉取/更新上游（覆盖本目录）
git clone --depth 1 https://github.com/lanyz1/TGSEC-Qtzuu.git kb\tgsec-qtzuu-new
Remove-Item kb\tgsec-qtzuu -Recurse -Force
Move-Item kb\tgsec-qtzuu-new kb\tgsec-qtzuu

# 2) 重新提炼路由表（域清单 / 技能路由 / 手法分册 / 脚本清单都会刷新）
python skills\tgsec-kb\scripts\build_routing.py

# 3) 回归一下工具
python scripts\test-kb-tools.py
```

## 磁盘提示

知识库约 150 MB（其中 `domains/0day-exploits` 占 57 MB）。不需要它时，删掉本目录即可；
`skills/tgsec-kb` 的路由与检索脚本会在缺库时明确报错，不会静默失败。

## 解压提示（路径长度）

知识库里有一条超过 260 字符的深层路径（`domains/0day-exploits/poc-catalog/vuln-wiki/2026/06/…`）。
本机已开启长路径支持（`HKLM\SYSTEM\CurrentControlSet\Control\FileSystem\LongPathsEnabled = 1`）。
在**未开启**该开关的机器上解压时，建议用 **7-Zip** 或 `tar -xf`（它们自身处理长路径），
或先执行一次：

```powershell
Set-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name LongPathsEnabled -Value 1 -Type DWord
```


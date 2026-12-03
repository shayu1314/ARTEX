---
name: kbc-port-accept-then-close
description: 当端口扫描显示目标端口 open 但服务无响应/连接被关闭时使用：判定 accept-then-close 假开放，并系统化穷尽多源视角验证，避免把白名单端口误判为可攻击面。
---
# accept-then-close 假开放端口识别与多视角验证

## 何时用
nmap/资产库标某端口 open（如 postgresql 5432），但 psql/pg_isready 返回 "no response"、"server closed the connection unexpectedly"。

## 机制
三种过滤行为的指纹区分：
- **DROP**：connect 超时（无响应）
- **REJECT**：connection refused（立即 RST）
- **accept-then-close**：TCP 三次握手成功（connect 返回 OK），但发送任意字节后对端立即关闭、recv 得 0 字节——典型于 nginx stream `allow/deny` 白名单、TCP wrapper、端口敲门类机制。**这是"假开放"，认证/爆破/CVE 全部不可达，因为协议握手从未发生。**

## 验证步骤
1. **原始协议探针**（python socket，比 psql 报错信息更准）：发该端口协议的特征字节，recv 读回显：
```python
import socket, struct
s=socket.socket(); s.settimeout(10)
s.connect(('IP',PORT))
s.sendall(struct.pack('!ii',8,80877103))  # PostgreSQL SSLRequest；MySQL 发握手探测、Redis 发 PING\r\n
d=s.recv(16)  # EMPTY=accept-then-close；有数据=真服务
```
2. **多 payload 交叉**：协议原生包 + HTTP GET + 裸垃圾字节，全 EMPTY 才定论。
3. **重试 ×3**（排除限速/抖动），**knock-then-retry**（先触碰同主机其他开放端口再回连，排除简单端口敲门）。
4. **换源视角**：
   - UDealProxy HTTP 代理：`curl -x "$PROXY"`；注意它不支持 CONNECT 隧道（CONNECT 得空响应），只能转发明文 HTTP。
   - Tor 兜底：`curl --socks5-hostname 127.0.0.1:9050 telnet://IP:PORT`（telnet 通道可发任意字节），且**必须做对照组**——同一 Tor 线路测一个已知开放端口，区分"目标拒绝 Tor 出口"与"Tor 线路本身坏了"。
   - UDealProxy 转发目标端口时若收到网关层 60x（如 602/19B）说明出口 IP 被过滤，该通道对该目标作废。
5. **结论口径**：accept-then-close 记 observed 事实，注明"白名单最可能（DROP 会超时、REJECT 会 refused）"；爆破/注入/RCE 全标不可测待确认。

## 后续联动（写给规划者）
accept-then-close = 源 IP 白名单 → 拿到同主机立足点后 `127.0.0.1:PORT` 回环访问即绕过过滤；SSRF/webhook 出网点可作为应用内网视角跳板。

## 坑点
- curl telnet + `-o` 文件 0 字节时不落盘，改看 stdout 或加 `-w "%{size_download}"`。
- python 输出无 `-u` 会被缓冲，长探测卡住时先怀疑缓冲再怀疑网络。
- Tor 对某些主机整体被拒时对照组也失败，此时 Tor 无增量信息，直接放弃该视角别反复重试。
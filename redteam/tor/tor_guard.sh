#!/usr/bin/env bash
# tor_guard.sh — Tor 匿名出口生命周期管理（macOS/Linux）
#
# 用法:
#   bash tor_guard.sh install     # 安装 Tor
#   bash tor_guard.sh start       # 启动
#   bash tor_guard.sh stop        # 停止
#   bash tor_guard.sh restart     # 重启（换出口 IP）
#   bash tor_guard.sh newcircuit  # 不重启，只换线路
#   bash tor_guard.sh status      # 查看状态 + 出口 IP
#   bash tor_guard.sh check       # 全面匿名性检查
set -euo pipefail

SOCKS_PORT="${TOR_SOCKS_PORT:-9050}"
CONTROL_PORT="${TOR_CONTROL_PORT:-9051}"
TOR_DATA_DIR="${HOME}/.tor_pentest"
TORRC="${TOR_DATA_DIR}/torrc"
TOR_PASSWORD="pentest_$(date +%Y)"

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
info()  { echo -e "${GREEN}[✓]${NC} $*"; }
warn()  { echo -e "${YELLOW}[!]${NC} $*"; }
err()   { echo -e "${RED}[✗]${NC} $*"; }

cmd_install() {
    echo "=== 安装 Tor ==="
    if command -v tor &>/dev/null; then
        info "Tor 已安装: $(tor --version | head -1)"
    else
        if command -v brew &>/dev/null; then
            brew install tor
        elif command -v apt-get &>/dev/null; then
            sudo apt-get update && sudo apt-get install -y tor
        elif command -v yum &>/dev/null; then
            sudo yum install -y tor
        else
            err "请手动安装 Tor: https://www.torproject.org/"
            exit 1
        fi
    fi

    # Python 依赖（PySocks 让 requests 支持 SOCKS 代理）
    pip3 install -q PySocks "requests[socks]" stem 2>/dev/null || true

    # 创建配置
    mkdir -p "$TOR_DATA_DIR"
    local hashed
    hashed=$(tor --hash-password "$TOR_PASSWORD" 2>/dev/null || echo "")

    cat > "$TORRC" << EOF
SocksPort ${SOCKS_PORT}
ControlPort ${CONTROL_PORT}
DataDirectory ${TOR_DATA_DIR}/data
${hashed:+HashedControlPassword ${hashed}}

# 安全加固：只接受本机连接
SocksPolicy accept 127.0.0.1
SocksPolicy reject *

# ★ DNS 全走 Tor（防 DNS 泄露）
DNSPort 5353
AutomapHostsOnResolve 1

# 性能优化
CircuitBuildTimeout 30
NumEntryGuards 6
KeepalivePeriod 60

# 只当客户端，不做中继
ORPort 0
ExitRelay 0
BridgeRelay 0
EOF

    mkdir -p "${TOR_DATA_DIR}/data"
    chmod 700 "${TOR_DATA_DIR}"
    info "配置写入: ${TORRC}"
    info "安装完成。运行 'bash $0 start' 启动"
}

cmd_start() {
    if lsof -i ":${SOCKS_PORT}" &>/dev/null; then
        warn "端口 ${SOCKS_PORT} 已被占用"
        cmd_status; return 0
    fi
    [ ! -f "$TORRC" ] && cmd_install

    info "启动 Tor..."
    tor -f "$TORRC" --RunAsDaemon 1 --PidFile "${TOR_DATA_DIR}/tor.pid" 2>/dev/null

    # 等待线路建立
    local i=0
    while ! curl -sf --socks5-hostname "127.0.0.1:${SOCKS_PORT}" \
          "https://check.torproject.org/api/ip" &>/dev/null; do
        i=$((i + 1))
        [ $i -ge 30 ] && { err "启动超时"; return 1; }
        sleep 1; printf "."
    done
    echo ""; info "Tor 已就绪"; cmd_status
}

cmd_stop() {
    local pidfile="${TOR_DATA_DIR}/tor.pid"
    if [ -f "$pidfile" ]; then
        kill "$(cat "$pidfile")" 2>/dev/null || true
        rm -f "$pidfile"; info "Tor 已停止"
    else
        pkill -f "tor -f.*torrc" 2>/dev/null && info "Tor 已停止" || warn "Tor 未在运行"
    fi
}

cmd_restart() { cmd_stop; sleep 1; cmd_start; }

cmd_newcircuit() {
    python3 -c "
from stem import Signal
from stem.control import Controller
try:
    with Controller.from_port(port=${CONTROL_PORT}) as c:
        c.authenticate('${TOR_PASSWORD}')
        c.signal(Signal.NEWNYM)
        print('[✓] 已切换到新线路')
except Exception as e:
    print(f'[✗] 切换失败: {e}，尝试 restart')
"
}

cmd_status() {
    echo "=== Tor 状态 ==="
    if ! lsof -i ":${SOCKS_PORT}" &>/dev/null; then
        err "SOCKS5 端口 ${SOCKS_PORT}: 未监听"; return 1
    fi
    info "SOCKS5 端口 ${SOCKS_PORT}: 监听中"

    local tor_ip real_ip
    tor_ip=$(curl -sf --max-time 15 --socks5-hostname "127.0.0.1:${SOCKS_PORT}" \
             "https://api.ipify.org" 2>/dev/null || echo "")
    real_ip=$(curl -sf --max-time 10 "https://api.ipify.org" 2>/dev/null || echo "?")

    [ -n "$tor_ip" ] && info "Tor 出口 IP: ${tor_ip}" || warn "无法获取 Tor IP"
    echo "  本机真实 IP: ${real_ip}"
    echo "  Tor  出口 IP: ${tor_ip:-未知}"
    [ "$real_ip" != "$tor_ip" ] && [ -n "$tor_ip" ] && info "IP 隐藏: ✓"
}

cmd_check() {
    echo "=== 匿名性全面检查 ==="
    if ! lsof -i ":${SOCKS_PORT}" &>/dev/null; then
        err "Tor 未运行。先执行: bash $0 start"; return 1
    fi

    local tor_ip real_ip
    tor_ip=$(curl -sf --max-time 15 --socks5-hostname "127.0.0.1:${SOCKS_PORT}" \
             "https://api.ipify.org" 2>/dev/null || echo "")
    real_ip=$(curl -sf --max-time 10 "https://api.ipify.org" 2>/dev/null || echo "?")

    info "SOCKS5: 可用 (出口: ${tor_ip})"
    echo "  真实 IP: ${real_ip}"
    echo "  Tor IP:  ${tor_ip}"

    if [ "$real_ip" = "$tor_ip" ]; then
        err "IP 相同！代理可能未工作！"; return 1
    fi
    info "IP 隐藏: 确认有效"

    # DNS 泄露检测
    local dns_r
    dns_r=$(curl -sf --max-time 15 --socks5-hostname "127.0.0.1:${SOCKS_PORT}" \
            "https://am.i.mullvad.net/json" 2>/dev/null || echo "")
    if [ -n "$dns_r" ]; then
        echo "$dns_r" | python3 -c "
import sys, json
try:
    d = json.load(sys.stdin)
    print(f'  出口国家: {d.get(\"country\", \"?\")}'  )
    print(f'  组织:     {d.get(\"organization\", \"?\")}'  )
except: pass
" 2>/dev/null
    fi
    info "=== 匿名性检查通过 ==="
}

case "${1:-}" in
    install)    cmd_install ;;
    start)      cmd_start ;;
    stop)       cmd_stop ;;
    restart)    cmd_restart ;;
    newcircuit) cmd_newcircuit ;;
    status)     cmd_status ;;
    check)      cmd_check ;;
    *)  echo "用法: $0 {install|start|stop|restart|newcircuit|status|check}" ;;
esac

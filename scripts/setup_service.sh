#!/bin/bash
# -*- coding: utf-8 -*-
"""
服务管理脚本
用于启动、停止、重启监控服务
"""

SERVICE_NAME="proxy-monitor"
INSTALL_DIR="/opt/proxy-monitor"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

print_message() {
    local color=$1
    local message=$2
    echo -e "${color}${message}${NC}"
}

show_status() {
    echo ""
    print_message $BLUE "=========================================="
    print_message $BLUE "代理监控服务状态"
    print_message $BLUE "=========================================="

    systemctl status $SERVICE_NAME --no-pager

    echo ""
    print_message $BLUE "最近日志:"
    journalctl -u $SERVICE_NAME -n 10 --no-pager
}

start_service() {
    print_message $BLUE "启动代理监控服务..."
    systemctl start $SERVICE_NAME
    sleep 2

    if systemctl is-active --quiet $SERVICE_NAME; then
        print_message $GREEN "服务启动成功"
        systemctl enable $SERVICE_NAME >/dev/null 2>&1
        print_message $GREEN "已设置开机自启动"
    else
        print_message $RED "服务启动失败"
        journalctl -u $SERVICE_NAME -n 5 --no-pager
        exit 1
    fi
}

stop_service() {
    print_message $BLUE "停止代理监控服务..."
    systemctl stop $SERVICE_NAME
    sleep 2

    if systemctl is-active --quiet $SERVICE_NAME; then
        print_message $RED "服务停止失败"
        exit 1
    else
        print_message $GREEN "服务已停止"
    fi
}

restart_service() {
    print_message $BLUE "重启代理监控服务..."
    systemctl restart $SERVICE_NAME
    sleep 3

    if systemctl is-active --quiet $SERVICE_NAME; then
        print_message $GREEN "服务重启成功"
    else
        print_message $RED "服务重启失败"
        journalctl -u $SERVICE_NAME -n 5 --no-pager
        exit 1
    fi
}

reload_config() {
    print_message $BLUE "重新加载配置..."
    systemctl reload $SERVICE_NAME 2>/dev/null || systemctl restart $SERVICE_NAME
    sleep 2

    if systemctl is-active --quiet $SERVICE_NAME; then
        print_message $GREEN "配置重新加载成功"
    else
        print_message $RED "配置重新加载失败"
        exit 1
    fi
}

show_logs() {
    local lines=${1:-50}
    print_message $BLUE "显示最近 $lines 行日志:"
    journalctl -u $SERVICE_NAME -n $lines --no-pager
}

follow_logs() {
    print_message $BLUE "实时跟踪日志 (Ctrl+C 停止):"
    journalctl -u $SERVICE_NAME -f
}

check_config() {
    print_message $BLUE "检查配置文件..."

    config_file="/etc/proxy-monitor/config.json"
    if [ ! -f "$config_file" ]; then
        print_message $RED "配置文件不存在: $config_file"
        exit 1
    fi

    # 检查JSON格式
    python3 -c "
import json
try:
    with open('$config_file', 'r', encoding='utf-8') as f:
        json.load(f)
    print('✓ 配置文件格式正确')
except json.JSONDecodeError as e:
    print(f'✗ 配置文件格式错误: {e}')
    exit(1)
except Exception as e:
    print(f'✗ 读取配置文件失败: {e}')
    exit(1)
"

    if [ $? -eq 0 ]; then
        print_message $GREEN "配置文件检查通过"
    else
        print_message $RED "配置文件检查失败"
        exit 1
    fi
}

backup_data() {
    print_message $BLUE "备份数据和配置..."

    backup_dir="/tmp/proxy-monitor-backup-$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$backup_dir"

    # 备份数据库
    if [ -f "$INSTALL_DIR/data/proxy_monitor.db" ]; then
        cp "$INSTALL_DIR/data/proxy_monitor.db" "$backup_dir/"
        print_message $GREEN "数据库已备份"
    fi

    # 备份配置
    if [ -f "/etc/proxy-monitor/config.json" ]; then
        cp "/etc/proxy-monitor/config.json" "$backup_dir/"
        print_message $GREEN "配置文件已备份"
    fi

    # 备份日志
    if [ -d "$INSTALL_DIR/logs" ]; then
        cp -r "$INSTALL_DIR/logs" "$backup_dir/"
        print_message $GREEN "日志文件已备份"
    fi

    print_message $GREEN "备份完成，位置: $backup_dir"
}

show_help() {
    echo ""
    print_message $BLUE "代理监控服务管理脚本"
    echo ""
    echo "用法: $0 {start|stop|restart|reload|status|logs|follow|check|backup|help}"
    echo ""
    echo "命令说明:"
    echo "  start   - 启动服务"
    echo "  stop    - 停止服务"
    echo "  restart - 重启服务"
    echo "  reload  - 重新加载配置"
    echo "  status  - 显示服务状态"
    echo "  logs    - 显示最近日志 (可选参数: 行数)"
    echo "  follow  - 实时跟踪日志"
    echo "  check   - 检查配置文件"
    echo "  backup  - 备份数据和配置"
    echo "  help    - 显示此帮助"
    echo ""
}

# 检查是否为root用户 (某些操作需要)
check_root() {
    if [[ $EUID -ne 0 ]]; then
        print_message $YELLOW "提示: 某些操作可能需要root权限"
    fi
}

# 主函数
main() {
    check_root

    case "$1" in
        start)
            start_service
            ;;
        stop)
            stop_service
            ;;
        restart)
            restart_service
            ;;
        reload)
            reload_config
            ;;
        status)
            show_status
            ;;
        logs)
            show_logs $2
            ;;
        follow)
            follow_logs
            ;;
        check)
            check_config
            ;;
        backup)
            backup_data
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            print_message $RED "未知命令: $1"
            show_help
            exit 1
            ;;
    esac
}

main "$@"
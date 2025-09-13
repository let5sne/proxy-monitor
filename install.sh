#!/bin/bash
# -*- coding: utf-8 -*-
"""
代理监控工具安装脚本
支持在Linux服务器上快速安装和配置
"""

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 配置变量
INSTALL_DIR="/opt/proxy-monitor"
SERVICE_USER="proxy-monitor"
SERVICE_NAME="proxy-monitor"
PYTHON_VERSION="3.8"

# 打印带颜色的消息
print_message() {
    local color=$1
    local message=$2
    echo -e "${color}${message}${NC}"
}

# 检查是否为root用户
check_root() {
    if [[ $EUID -ne 0 ]]; then
        print_message $RED "此脚本需要root权限运行"
        print_message $YELLOW "请使用: sudo $0"
        exit 1
    fi
}

# 检测Linux发行版
detect_os() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        OS=$NAME
        VERSION=$VERSION_ID
    else
        print_message $RED "无法检测操作系统类型"
        exit 1
    fi

    print_message $BLUE "检测到操作系统: $OS $VERSION"
}

# 安装依赖包
install_dependencies() {
    print_message $BLUE "正在安装系统依赖..."

    if [[ "$OS" == *"Ubuntu"* ]] || [[ "$OS" == *"Debian"* ]]; then
        apt-get update
        apt-get install -y python3 python3-pip python3-venv curl wget git sqlite3
    elif [[ "$OS" == *"CentOS"* ]] || [[ "$OS" == *"Red Hat"* ]] || [[ "$OS" == *"Rocky"* ]]; then
        yum update -y
        yum install -y python3 python3-pip curl wget git sqlite
    elif [[ "$OS" == *"Fedora"* ]]; then
        dnf update -y
        dnf install -y python3 python3-pip curl wget git sqlite
    else
        print_message $YELLOW "未识别的操作系统，尝试通用安装方法..."
        # 尝试使用包管理器
        command -v apt-get >/dev/null && apt-get update && apt-get install -y python3 python3-pip python3-venv curl wget git sqlite3
        command -v yum >/dev/null && yum install -y python3 python3-pip curl wget git sqlite
        command -v dnf >/dev/null && dnf install -y python3 python3-pip curl wget git sqlite
    fi

    print_message $GREEN "系统依赖安装完成"
}

# 检查Python版本
check_python() {
    print_message $BLUE "检查Python版本..."

    python3_version=$(python3 --version 2>&1 | awk '{print $2}' | cut -d. -f1,2)
    required_version="3.8"

    if [ "$(printf '%s\n' "$required_version" "$python3_version" | sort -V | head -n1)" = "$required_version" ]; then
        print_message $GREEN "Python版本检查通过: $python3_version"
    else
        print_message $RED "Python版本过低，需要 $required_version 或更高版本"
        exit 1
    fi
}

# 创建服务用户
create_user() {
    print_message $BLUE "创建服务用户..."

    if id "$SERVICE_USER" &>/dev/null; then
        print_message $YELLOW "用户 $SERVICE_USER 已存在"
    else
        useradd -r -s /bin/false -d $INSTALL_DIR $SERVICE_USER
        print_message $GREEN "用户 $SERVICE_USER 创建完成"
    fi
}

# 创建安装目录
create_directories() {
    print_message $BLUE "创建安装目录..."

    mkdir -p $INSTALL_DIR
    mkdir -p $INSTALL_DIR/{src,config,logs,data,reports,scripts}
    mkdir -p /var/log/proxy-monitor
    mkdir -p /etc/proxy-monitor

    print_message $GREEN "目录创建完成"
}

# 复制文件
copy_files() {
    print_message $BLUE "复制程序文件..."

    # 复制源代码
    cp -r src/* $INSTALL_DIR/src/
    cp proxy_monitor_cli.py $INSTALL_DIR/
    cp requirements.txt $INSTALL_DIR/

    # 复制配置文件
    cp config/config.json /etc/proxy-monitor/config.json
    ln -sf /etc/proxy-monitor/config.json $INSTALL_DIR/config/config.json

    print_message $GREEN "文件复制完成"
}

# 安装Python依赖
install_python_deps() {
    print_message $BLUE "安装Python依赖..."

    cd $INSTALL_DIR
    python3 -m venv venv
    source venv/bin/activate
    pip install --upgrade pip
    pip install -r requirements.txt

    print_message $GREEN "Python依赖安装完成"
}

# 创建启动脚本
create_startup_script() {
    print_message $BLUE "创建启动脚本..."

    cat > $INSTALL_DIR/start.sh << 'EOF'
#!/bin/bash
cd /opt/proxy-monitor
source venv/bin/activate
python3 proxy_monitor_cli.py start --config /etc/proxy-monitor/config.json
EOF

    chmod +x $INSTALL_DIR/start.sh

    print_message $GREEN "启动脚本创建完成"
}

# 创建systemd服务
create_systemd_service() {
    print_message $BLUE "创建systemd服务..."

    cat > /etc/systemd/system/$SERVICE_NAME.service << EOF
[Unit]
Description=Proxy Monitor Service
After=network.target

[Service]
Type=simple
User=$SERVICE_USER
Group=$SERVICE_USER
WorkingDirectory=$INSTALL_DIR
Environment=PATH=$INSTALL_DIR/venv/bin
ExecStart=$INSTALL_DIR/venv/bin/python $INSTALL_DIR/proxy_monitor_cli.py start --config /etc/proxy-monitor/config.json
ExecReload=/bin/kill -HUP \$MAINPID
Restart=always
RestartSec=10

# 日志配置
StandardOutput=append:/var/log/proxy-monitor/service.log
StandardError=append:/var/log/proxy-monitor/service.log

# 安全配置
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/log/proxy-monitor $INSTALL_DIR/data $INSTALL_DIR/logs

[Install]
WantedBy=multi-user.target
EOF

    systemctl daemon-reload
    print_message $GREEN "systemd服务创建完成"
}

# 创建命令行链接
create_cli_link() {
    print_message $BLUE "创建命令行工具链接..."

    cat > /usr/local/bin/proxy-monitor << EOF
#!/bin/bash
cd $INSTALL_DIR
source venv/bin/activate
python3 proxy_monitor_cli.py --config /etc/proxy-monitor/config.json "\$@"
EOF

    chmod +x /usr/local/bin/proxy-monitor
    print_message $GREEN "命令行工具链接创建完成"
}

# 设置权限
set_permissions() {
    print_message $BLUE "设置文件权限..."

    chown -R $SERVICE_USER:$SERVICE_USER $INSTALL_DIR
    chown -R $SERVICE_USER:$SERVICE_USER /var/log/proxy-monitor
    chown $SERVICE_USER:$SERVICE_USER /etc/proxy-monitor/config.json

    chmod 755 $INSTALL_DIR
    chmod 755 $INSTALL_DIR/proxy_monitor_cli.py
    chmod 644 /etc/proxy-monitor/config.json
    chmod 755 /var/log/proxy-monitor

    print_message $GREEN "权限设置完成"
}

# 创建示例配置
create_sample_config() {
    print_message $BLUE "更新配置文件..."

    # 如果不存在示例代理配置，添加一些示例
    python3 << 'EOF'
import json
import os

config_path = '/etc/proxy-monitor/config.json'
if os.path.exists(config_path):
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)

    # 更新日志路径
    config['logging'] = {
        "level": "INFO",
        "max_file_size": "10MB",
        "backup_count": 5
    }

    # 如果没有配置代理，添加示例
    if not config.get('proxies'):
        config['proxies'] = [
            {
                "name": "示例HTTP代理",
                "type": "http",
                "host": "proxy.example.com",
                "port": 8080,
                "username": "",
                "password": "",
                "enabled": False
            }
        ]

    # 如果没有配置测试URL，添加默认
    if not config.get('test_urls'):
        config['test_urls'] = [
            "http://httpbin.org/ip",
            "https://httpbin.org/user-agent"
        ]

    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

    print("配置文件更新完成")
EOF

    print_message $GREEN "配置文件更新完成"
}

# 安装完成信息
show_completion_info() {
    print_message $GREEN "============================================"
    print_message $GREEN "代理监控工具安装完成!"
    print_message $GREEN "============================================"
    echo ""
    print_message $YELLOW "安装位置: $INSTALL_DIR"
    print_message $YELLOW "配置文件: /etc/proxy-monitor/config.json"
    print_message $YELLOW "日志目录: /var/log/proxy-monitor"
    echo ""
    print_message $BLUE "常用命令:"
    echo "  # 查看帮助"
    echo "  proxy-monitor --help"
    echo ""
    echo "  # 编辑配置文件"
    echo "  sudo nano /etc/proxy-monitor/config.json"
    echo ""
    echo "  # 启动服务"
    echo "  sudo systemctl start $SERVICE_NAME"
    echo "  sudo systemctl enable $SERVICE_NAME"
    echo ""
    echo "  # 查看状态"
    echo "  proxy-monitor status"
    echo ""
    echo "  # 查看日志"
    echo "  sudo journalctl -u $SERVICE_NAME -f"
    echo ""
    print_message $YELLOW "请先编辑配置文件 /etc/proxy-monitor/config.json 配置您的代理服务器"
    print_message $YELLOW "然后启动服务: sudo systemctl start $SERVICE_NAME"
}

# 卸载函数
uninstall() {
    print_message $YELLOW "开始卸载代理监控工具..."

    # 停止服务
    systemctl stop $SERVICE_NAME 2>/dev/null || true
    systemctl disable $SERVICE_NAME 2>/dev/null || true

    # 删除服务文件
    rm -f /etc/systemd/system/$SERVICE_NAME.service
    systemctl daemon-reload

    # 删除文件
    rm -rf $INSTALL_DIR
    rm -f /usr/local/bin/proxy-monitor
    rm -rf /var/log/proxy-monitor
    rm -rf /etc/proxy-monitor

    # 删除用户
    userdel $SERVICE_USER 2>/dev/null || true

    print_message $GREEN "卸载完成"
}

# 主函数
main() {
    echo ""
    print_message $BLUE "=========================================="
    print_message $BLUE "代理监控工具安装脚本"
    print_message $BLUE "=========================================="
    echo ""

    # 检查参数
    if [[ "$1" == "uninstall" ]]; then
        check_root
        uninstall
        exit 0
    fi

    check_root
    detect_os
    install_dependencies
    check_python
    create_user
    create_directories
    copy_files
    install_python_deps
    create_startup_script
    create_systemd_service
    create_cli_link
    set_permissions
    create_sample_config
    show_completion_info
}

# 运行主函数
main "$@"
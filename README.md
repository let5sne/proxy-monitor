# 代理监控工具

一款专为Linux服务器设计的代理服务器性能监控工具，支持HTTP/HTTPS/SOCKS代理的实时监控、性能分析和告警通知。

## 🚀 主要功能

- **多协议支持**: 支持HTTP、HTTPS、SOCKS4、SOCKS5代理监控
- **实时监控**: 实时检测代理服务器连接性和响应时间
- **性能分析**: 统计成功率、响应时间、吞吐量等关键指标
- **智能告警**: 支持邮件告警，可自定义告警规则和阈值
- **数据存储**: SQLite数据库存储历史数据，支持数据导出
- **报告生成**: 生成详细的监控报告和趋势分析
- **命令行界面**: 友好的CLI工具，支持一键安装和管理
- **服务化运行**: 支持systemd服务，开机自启动

## 📋 系统要求

- **操作系统**: Linux (Ubuntu/Debian/CentOS/RHEL/Fedora/Rocky Linux)
- **Python版本**: Python 3.8 或更高版本
- **权限**: root权限 (仅安装时需要)
- **内存**: 至少 512MB RAM
- **磁盘**: 至少 100MB 可用空间

## ⚡ 快速安装

### 1. 下载安装包

```bash
# 下载项目代码
git clone https://github.com/your-repo/proxy-monitor.git
cd proxy-monitor

# 或直接下载压缩包并解压
wget https://github.com/your-repo/proxy-monitor/archive/main.zip
unzip main.zip && cd proxy-monitor-main
```

### 2. 运行安装脚本

```bash
# 使用root权限运行安装脚本
sudo ./install.sh
```

安装脚本会自动完成以下操作：
- 检测操作系统并安装系统依赖
- 创建专用服务用户
- 安装Python依赖包
- 配置systemd服务
- 创建命令行工具链接
- 设置合适的文件权限

### 3. 配置代理服务器

编辑配置文件，添加您的代理服务器信息：

```bash
sudo nano /etc/proxy-monitor/config.json
```

配置示例：

```json
{
  "monitor": {
    "interval": 30,
    "timeout": 10,
    "retries": 3,
    "concurrent_checks": 5
  },
  "proxies": [
    {
      "name": "生产代理1",
      "type": "http",
      "host": "proxy1.company.com",
      "port": 8080,
      "username": "user1",
      "password": "pass1",
      "enabled": true
    },
    {
      "name": "备用代理",
      "type": "socks5",
      "host": "proxy2.company.com",
      "port": 1080,
      "username": "",
      "password": "",
      "enabled": true
    }
  ],
  "test_urls": [
    "http://httpbin.org/ip",
    "https://httpbin.org/user-agent",
    "http://www.google.com"
  ],
  "alerts": {
    "response_time_threshold": 5000,
    "failure_rate_threshold": 20,
    "enable_email": false,
    "smtp_server": "smtp.company.com",
    "smtp_port": 587,
    "smtp_username": "monitor@company.com",
    "smtp_password": "password",
    "sender_email": "monitor@company.com",
    "email_recipients": ["admin@company.com"]
  }
}
```

### 4. 启动服务

```bash
# 启动监控服务
sudo systemctl start proxy-monitor

# 设置开机自启动
sudo systemctl enable proxy-monitor

# 查看服务状态
sudo systemctl status proxy-monitor
```

## 📊 使用指南

### 命令行工具

安装完成后，您可以使用 `proxy-monitor` 命令进行各种操作：

```bash
# 查看帮助
proxy-monitor --help

# 查看监控状态
proxy-monitor status

# 测试指定代理
proxy-monitor test "生产代理1"

# 列出所有代理
proxy-monitor list

# 添加新代理
proxy-monitor add "新代理" http 192.168.1.100 8080 --username user --password pass

# 移除代理
proxy-monitor remove "代理名称"

# 显示监控报告
proxy-monitor report summary
proxy-monitor report detailed --proxy-name "生产代理1" --hours 24

# 显示告警信息
proxy-monitor alerts --hours 24
proxy-monitor alerts --active

# 导出数据
proxy-monitor export csv /tmp/monitor_data.csv --hours 24
proxy-monitor export report /tmp/report.txt --report-type summary
```

### 监控报告

工具提供多种类型的监控报告：

1. **摘要报告**: 显示所有代理的基本状态
2. **详细报告**: 显示单个代理的详细性能数据
3. **趋势报告**: 显示性能趋势和排名
4. **告警报告**: 显示告警统计和详情

### 告警配置

系统支持多种告警规则：

- **响应时间告警**: 当平均响应时间超过阈值时触发
- **失败率告警**: 当失败率超过设定百分比时触发
- **连续失败告警**: 当连续失败次数达到阈值时触发
- **成功率告警**: 当成功率低于设定值时触发

## 🔧 高级配置

### 邮件告警配置

在配置文件中启用邮件告警：

```json
{
  "alerts": {
    "enable_email": true,
    "smtp_server": "smtp.gmail.com",
    "smtp_port": 587,
    "smtp_username": "your-email@gmail.com",
    "smtp_password": "your-app-password",
    "sender_email": "your-email@gmail.com",
    "email_recipients": [
      "admin1@company.com",
      "admin2@company.com"
    ]
  }
}
```

### 性能调优

根据您的环境调整监控参数：

```json
{
  "monitor": {
    "interval": 60,           // 监控间隔(秒)
    "timeout": 15,            // 请求超时(秒)
    "retries": 2,             // 重试次数
    "concurrent_checks": 10   // 并发检查数
  }
}
```

### 日志配置

调整日志级别和大小：

```json
{
  "logging": {
    "level": "INFO",          // DEBUG, INFO, WARNING, ERROR
    "max_file_size": "50MB",  // 日志文件最大大小
    "backup_count": 10        // 备份文件数量
  }
}
```

## 📁 文件结构

```
/opt/proxy-monitor/          # 安装目录
├── src/                     # 源代码
├── config/                  # 配置文件链接
├── logs/                    # 应用日志
├── data/                    # 数据库文件
├── reports/                 # 生成的报告
└── venv/                    # Python虚拟环境

/etc/proxy-monitor/          # 配置目录
└── config.json              # 主配置文件

/var/log/proxy-monitor/      # 系统日志
└── service.log              # 服务日志
```

## 🔍 故障排除

### 常见问题

1. **服务无法启动**
   ```bash
   # 检查服务状态
   sudo systemctl status proxy-monitor

   # 查看详细日志
   sudo journalctl -u proxy-monitor -f
   ```

2. **代理测试失败**
   ```bash
   # 手动测试代理连接
   proxy-monitor test "代理名称"

   # 检查代理配置
   proxy-monitor list
   ```

3. **告警邮件发送失败**
   - 检查SMTP配置是否正确
   - 确认邮箱密码或应用密码
   - 检查网络连接和防火墙设置

4. **性能问题**
   - 减少并发检查数量
   - 增加监控间隔
   - 检查系统资源使用情况

### 日志查看

```bash
# 查看服务日志
sudo journalctl -u proxy-monitor -f

# 查看应用日志
sudo tail -f /opt/proxy-monitor/logs/proxy_monitor.log

# 查看错误日志
sudo tail -f /opt/proxy-monitor/logs/errors.log

# 查看性能日志
sudo tail -f /opt/proxy-monitor/logs/performance.log
```

### 数据库维护

```bash
# 手动清理旧数据
cd /opt/proxy-monitor
sudo -u proxy-monitor python3 -c "
from src.data_storage import DatabaseManager
db = DatabaseManager()
db.cleanup_old_data(30)  # 清理30天前的数据
"
```

## 🚫 卸载

如需卸载工具：

```bash
sudo ./install.sh uninstall
```

这将完全移除所有文件、服务和用户账户。

## 📈 监控指标说明

- **总请求数**: 监控期间的请求总数
- **成功率**: 成功请求占总请求的百分比
- **失败率**: 失败请求占总请求的百分比
- **平均响应时间**: 所有成功请求的平均响应时间
- **中位数响应时间**: 响应时间的中位数
- **P95响应时间**: 95%的请求响应时间都在此值以下
- **最小/最大响应时间**: 监控期间的最快/最慢响应时间

## 🤝 技术支持

如有问题或建议，请通过以下方式联系：

- 提交Issue: [GitHub Issues](https://github.com/your-repo/proxy-monitor/issues)
- 邮件: support@company.com

## 📄 许可证

本项目采用 MIT 许可证，详见 [LICENSE](LICENSE) 文件。
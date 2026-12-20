# EL-ITP2-12 OpenWrt 适配配置
# 基底：friendlyarm_nanopi-r4s（RK3399 官方支持）
# 修改：网口 GPIO、WiFi GPIO、eMMC、屏幕背光

BOARD_NAME="elan-itp2-12"
BASE_BOARD="friendlyarm_nanopi-r4s"

# 硬件配置
# CPU: RK3399 (2xA72 + 4xA53)
# RAM: DDR3L 2GB/4GB
# 存储: eMMC 5.1
# 网口: RTL8201F (RMII)
# WiFi: AP6212 (SDIO0)
# BT: UART0
# 屏幕: 12" 1920x1080 eDP (OpenWrt 不需要显示)
# 触摸: GT9110 (OpenWrt 不需要)
# 音频: AK7755 + CX20921 (可选)

# OpenWrt 需要的最小配置：
# 1. eMMC 启动
# 2. 网口（RTL8201F RMII）
# 3. WiFi（AP6212 SDIO）
# 4. USB Host

echo "Board: $BOARD_NAME (base: $BASE_BOARD)"

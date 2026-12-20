# EL-ITP2-12 OpenWrt 板子配置
# 基于 nanopi-r4s（RK3399 官方支持），适配 EL-ITP2-12 硬件

# === 硬件配置 ===
# CPU: RK3399 (2xA72 + 4xA53)
# RAM: DDR3L 2GB/4GB
# 存储: eMMC 5.1
# 网口: RTL8201F (RMII, GPIO3_B7 reset)
# WiFi: AP6212 (SDIO0)
# BT: UART0
# USB: Type-C (USB2) + USB Host
# 屏幕: 12" 1920x1080 eDP (OpenWrt 不需要)
# 触摸: GT9110 (OpenWrt 不需要)

# === OpenWrt 分区 ===
# boot:  ext4 (kernel + dtb)
# rootfs: ext4 (OpenWrt 系统)

# === U-Boot 菜单 ===
# 开机 → U-Boot → 选 4 → 加载 OpenWrt boot 分区

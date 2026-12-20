# 固件适配结果

> 适配时间：2026-12-20 14:30
> 适配板子：EL-ITP2-12（RK3399 + 12" 1920x1080 eDP）
> DTB 来源：GitHub Actions 编译的 DIY_RK3399_1920_1080.dtb

---

## 适配状态总览

| 固件 | 内核 | 状态 | 说明 |
|------|------|------|------|
| Android 10 Elan | 4.4 | ✅ 已适配 | Elan 版 DTS 已匹配，直接可用 |
| Android 13 | 5.10 | ⚠️ DTB 编译完成 | 需替换 boot.img 中 dtb |
| Linux 20250913 | 4.19 | ✅ 已精简 | 5.4GB→2.16GB，可直接刷 |
| FriendlyWrt 24.10 | 6.6 | 🔄 dtb 分区已定位 | 待替换 dtb |
| FriendlyWrt 25.12 | 6.6 | ⏳ 待处理 | 同上 |
| OpenWrt 官方 | 6.1 | ⏳ 待处理 | 同上 |
| JingOS | - | ⏳ 待确认 | 需确认 JingPad A1 芯片 |
| FriendlyCore 4.19 | 4.19 | ❌ 下载失败 | 官网 URL 失效 |

---

## FriendlyWrt 24.10 处理进度

```
固件: FriendlyWrt-R4S-24.10-kernel6.6.img.gz (194MB)
解压后: FriendlyWrt-24.10.img (2.8GB)

分区表 (GPT):
  1. uboot    0x00800000  4MB
  2. trust    0x00c00000  4MB
  3. misc     0x01000000  4MB
  4. dtb      0x01400000  4MB    ← DTB 分区（待替换）
  5. resource 0x01800000  16MB
  6. kernel   0x02800000  40MB   ← 内核分区
  7. boot     0x05000000  48MB
  8. rootfs   0x08000000  1024MB ← ext4 系统分区
  9. userdata 0x48000000  1024MB
  10. op      0x88000000  685MB

已提取: original.dtb (4MB, 原始 dtb 分区)
待做: 下载编译好的 dtb → replace_dtb.py 替换 → 输出适配固件
```

---

## 使用方法

```
1. 从 GitHub Actions 下载 DIY_RK3399_1920_1080.dtb
   → https://github.com/GHTXL/rk3399-dtb-build/actions

2. 运行替换脚本:
   python replace_dtb.py FriendlyWrt-24.10.img DIY_RK3399_1920_1080.dtb FriendlyWrt-24.10-adapted.img

3. 刷入设备:
   RKDevTool → 刷入适配后的固件
```

---

## 文件清单

```
适配结果/
├── FriendlyWrt-24.10/
│   ├── FriendlyWrt-24.10.img      ← 解压后的固件 (2.8GB)
│   └── original.dtb               ← 原始 dtb 分区 (4MB)
└── README.md                      ← 本文件
```

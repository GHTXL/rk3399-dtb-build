# Android 10 boot.img DTB 定位结果

> 扫描时间：2026-12-21
> 扫描工具：verify_rkf.py（本地验证）

---

## 扫描结果

### boot.img (28.8MB)

```
Magic: ANDROID! (标准 Android boot.img header)
Kernel size: 27.7MB (header offset 8)
Ramdisk size: 256.0MB (header offset 12) ← 比文件还大！
Second size: 804662 (header offset 16)
Page size: 285212672 (header offset 20) ← 非标准！应为 4096
DTB size: 2 (header offset 40) ← 基本为 0

DTB magic (0xd00dfeed) 扫描：❌ 未找到
→ DTB 不在 boot.img 标准位置
→ header 非标准（page size 285MB、ramdisk 256MB 但文件仅 28.8MB）
→ Rockchip 非标准打包，DTB 可能被压缩或非标准嵌入
```

### dtbo.img (623 bytes)

```
DTB magic: ✅ 在 offset 0x3C 找到
DTB size: 559 bytes (0x22f)
→ 这是 DTBO 片段（叠加层），不是完整 DTB
→ 完整 DTB 在别处
```

### resource.img (358KB)

```
DTB magic: ❌ 未找到
```

### kernel.img (27.7MB)

```
Magic: 0x4c4e524b ("KRNL" little-endian)
→ Rockchip 专用 kernel 格式（非标准 ARM64 Image）
DTB magic: ❌ 未找到
```

### recovery.img (38.4MB)

```
Magic: ANDROID!
DTB magic: ❌ 未找到
```

---

## 结论

```
❌ DTB 不在 boot.img / dtbo.img / resource.img / kernel.img / recovery.img 中
   （通过 magic 0xd00dfeed 扫描均未找到完整 DTB）

可能原因：
  1. DTB 被 gzip/lz4 压缩嵌入 boot.img，magic 被压缩
  2. DTB 在 boot.img 非标准偏移，header 字段非标准
  3. DTB 由 U-Boot 从其他来源加载（如独立 dtb 分区，但 parameter.txt 中无 dtb 分区）

下一步（需要你确认）：
  → 用 imgRePacker 或 rkImageMaker 解包 boot.img
  → 确认 Rockchip 专用格式中 DTB 的实际位置
  → 或用 unpack_bootimg（Rockchip 修改版）解析 header
```

---

## 实际 GPT 确认（已本地验证）

```
uboot      4MB     (uboot.img 4MB ✅)
trust      4MB     (trust.img 4MB ✅)
misc      48KB     (misc.img 48KB ✅)
dtbo       8MB     (dtbo.img 623B, 分区 8MB)
vbmeta     2KB     (vbmeta.img 4KB)
boot      64MB     (boot.img 28.8MB → 分区 64MB) ← U-Boot 日志确认
recovery 128MB     (recovery.img 38.4MB → 分区 128MB) ← U-Boot 日志确认
backup    32MB     (U-Boot 日志确认)
super  ~1.5GB     (super.img 1.49GB)
oem       16MB     (oem.img 10.2MB → 分区 16MB)
userdata   剩余    (grow)

⚠️ parameter.txt 中 boot/recovery/backup 大小与实际不符
   以实际镜像文件大小 + U-Boot 日志为准
   备份时按实际扇区计算
```

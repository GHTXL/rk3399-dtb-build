#!/usr/bin/env python3
"""
verify_img.py - 镜像校验工具
用途：验证修改后的 boot.img / 固件结构是否正确
用法：
  python verify_img.py boot_patched.img
  python verify_img.py firmware.img --check-dtb
输出：结构化校验报告
"""
import os, sys, struct, argparse
from pathlib import Path

DTB_MAGIC = 0xd00dfeed
ANDROID_MAGIC = b'ANDROID!'
EXT4_MAGIC = 0xEF53

def verify_boot_img(filepath):
    """验证 boot.img 结构"""
    print(f"🔍 验证: {filepath}")
    print(f"  大小: {os.path.getsize(filepath)} bytes")

    with open(filepath, 'rb') as f:
        data = f.read()

    # 1. Magic
    magic = data[0:8]
    if magic == ANDROID_MAGIC:
        print(f"  ✅ 格式: ANDROID! (标准 Android boot.img)")
    else:
        print(f"  ⚠️  格式: {magic} (非标准，可能需要 Rockchip 工具)")

    # 2. Header 解析
    kernel_size = struct.unpack_from('<I', data, 8)[0]
    ramdisk_size = struct.unpack_from('<I', data, 12)[0]
    second_size = struct.unpack_from('<I', data, 16)[0]
    page_size = struct.unpack_from('<I', data, 20)[0]
    dtb_size = struct.unpack_from('<I', data, 40)[0] if len(data) > 44 else 0

    print(f"  Kernel: {kernel_size/1024/1024:.1f}MB")
    print(f"  Ramdisk: {ramdisk_size/1024/1024:.1f}MB")
    print(f"  Second: {second_size/1024/1024:.1f}MB")
    print(f"  Page size: {page_size}")
    print(f"  DTB size (header): {dtb_size/1024:.1f}KB")

    # 3. DTB 扫描
    dtb_found = False
    for i in range(0, len(data) - 8, 4):
        val = struct.unpack_from('<I', data, i)[0]
        if val == DTB_MAGIC:
            sz = struct.unpack_from('<I', data, i+4)[0]
            if sz > 0 and sz < len(data) - i and sz > 100:
                print(f"  ✅ DTB: offset=0x{i:08x} ({i/1048576:.1f}MB), size={sz} bytes ({sz/1024:.1f}KB)")
                dtb_found = True
                break

    if not dtb_found:
        print(f"  ❌ DTB: 未找到")

    # 4. ext4 检查（如果是 rootfs）
    if os.path.getsize(filepath) > 0x440:
        with open(filepath, 'rb') as f:
            f.seek(0x438)
            ext4_magic = struct.unpack('<H', f.read(2))[0]
        if ext4_magic == EXT4_MAGIC:
            print(f"  ✅ Rootfs: ext4 格式")

    return dtb_found

def verify_firmware(filepath):
    """验证固件"""
    print(f"🔍 验证: {filepath}")
    print(f"  大小: {os.path.getsize(filepath)/1024/1024/1024:.2f}GB")

    with open(filepath, 'rb') as f:
        data = f.read(4096)

    # Magic
    if data[0:3] == b'RKF':
        print(f"  ✅ 格式: RKF (Rockchip update.img)")
    elif data[0:8] == b'ANDROID!':
        print(f"  ✅ 格式: boot.img")
    else:
        # GPT
        f = open(filepath, 'rb')
        f.seek(512)
        gpt = f.read(8)
        f.close()
        if gpt == b'EFI PART':
            print(f"  ✅ 格式: 整盘镜像 (GPT)")
        else:
            print(f"  ⚠️  格式: 未知")

    # DTB 扫描
    with open(filepath, 'rb') as f:
        data = f.read()
    for i in range(0, len(data) - 8, 4):
        val = struct.unpack_from('<I', data, i)[0]
        if val == DTB_MAGIC:
            sz = struct.unpack_from('<I', data, i+4)[0]
            if sz > 0 and sz < len(data) - i:
                print(f"  ✅ DTB: offset=0x{i:08x} ({i/1048576:.1f}MB), size={sz} bytes")
                break
    else:
        print(f"  ❌ DTB: 未找到")

def main():
    parser = argparse.ArgumentParser(description='镜像校验')
    parser.add_argument('file', help='要校验的文件')
    parser.add_argument('--check-dtb', action='store_true', help='只检查 DTB')
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"❌ 文件不存在: {args.file}")
        return

    if args.file.endswith('.img') and 'boot' in args.file.lower():
        verify_boot_img(args.file)
    elif args.file.endswith('.img') and ('update' in args.file.lower() or 'firmware' in args.file.lower()):
        verify_firmware(args.file)
    else:
        verify_boot_img(args.file)

if __name__ == '__main__':
    main()

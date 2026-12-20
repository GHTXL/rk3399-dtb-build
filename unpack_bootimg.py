#!/usr/bin/env python3
"""
Android boot.img 解包/打包工具
标准 Android boot.img 格式：
  header (2048 bytes) + kernel + ramdisk + second + dtb
"""

import struct
import sys
import os

def unpack_bootimg(input_path, output_dir):
    """解包 boot.img"""
    os.makedirs(output_dir, exist_ok=True)

    with open(input_path, 'rb') as f:
        data = f.read()

    # Parse header
    magic = data[0:8]
    if magic != b'ANDROID!':
        print(f"Invalid magic: {magic}")
        return False

    kernel_size = struct.unpack_from('<I', data, 8)[0]
    ramdisk_size = struct.unpack_from('<I', data, 12)[0]
    second_size = struct.unpack_from('<I', data, 16)[0]
    # dtb_size at offset 20 (Android 13+)
    dtb_size = struct.unpack_from('<I', data, 20)[0] if len(data) > 24 else 0

    page_size = struct.unpack_from('<I', data, 36)[0] if len(data) > 40 else 4096

    print(f"Magic: {magic}")
    print(f"Kernel: {kernel_size} bytes ({kernel_size/1024/1024:.1f}MB)")
    print(f"Ramdisk: {ramdisk_size} bytes ({ramdisk_size/1024/1024:.1f}MB)")
    print(f"Second: {second_size} bytes")
    print(f"DTB: {dtb_size} bytes")
    print(f"Page size: {page_size}")

    # Calculate offsets
    header_size = 2048
    kernel_offset = header_size
    ramdisk_offset = kernel_offset + ((kernel_size + page_size - 1) // page_size) * page_size
    second_offset = ramdisk_offset + ((ramdisk_size + page_size - 1) // page_size) * page_size
    dtb_offset = second_offset + ((second_size + page_size - 1) // page_size) * page_size

    # Extract kernel
    if kernel_size > 0:
        kernel_data = data[kernel_offset:kernel_offset + kernel_size]
        with open(os.path.join(output_dir, 'kernel'), 'wb') as out:
            out.write(kernel_data)
        print(f"Extracted kernel: {kernel_size} bytes")

    # Extract ramdisk
    if ramdisk_size > 0:
        ramdisk_data = data[ramdisk_offset:ramdisk_offset + ramdisk_size]
        with open(os.path.join(output_dir, 'ramdisk.img'), 'wb') as out:
            out.write(ramdisk_data)
        print(f"Extracted ramdisk: {ramdisk_size} bytes")

    # Extract second
    if second_size > 0:
        second_data = data[second_offset:second_offset + second_size]
        with open(os.path.join(output_dir, 'second'), 'wb') as out:
            out.write(second_data)
        print(f"Extracted second: {second_size} bytes")

    # Extract dtb
    if dtb_size > 0 and dtb_offset + dtb_size <= len(data):
        dtb_data = data[dtb_offset:dtb_offset + dtb_size]
        with open(os.path.join(output_dir, 'dtb.img'), 'wb') as out:
            out.write(dtb_data)
        print(f"Extracted dtb: {dtb_size} bytes")

    # Write config
    cfg_path = os.path.join(output_dir, 'bootimg.cfg')
    with open(cfg_path, 'w') as cfg:
        cfg.write(f"kernel {kernel_size}\n")
        cfg.write(f"ramdisk {ramdisk_size}\n")
        cfg.write(f"second {second_size}\n")
        cfg.write(f"dtb {dtb_size}\n")
        cfg.write(f"pagesize {page_size}\n")

    print(f"\nAll files extracted to: {output_dir}")
    return True

if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: python unpack_bootimg.py <boot.img> <output_dir>")
        sys.exit(1)

    unpack_bootimg(sys.argv[1], sys.argv[2])

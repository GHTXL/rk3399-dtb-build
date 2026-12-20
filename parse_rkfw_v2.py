#!/usr/bin/env python3
"""
Rockchip 新版固件解析器
格式: RKFW header + BOOT section + 分区数据
"""

import struct
import sys
import os

def parse_rkfw_new(filepath):
    """解析 Rockchip 新版固件格式"""
    with open(filepath, 'rb') as f:
        # 读取 header
        header = f.read(256)

        if header[0:3] != b'RKF':
            print("不是 Rockchip firmware")
            return

        print(f"固件: {os.path.basename(filepath)}")
        print(f"大小: {os.path.getsize(filepath)/1024/1024/1024:.2f} GB")
        print()

        # 新版格式: header 后有 BOOT section
        # BOOT magic 在 0x66
        boot_magic = header[0x66:0x6A]
        print(f"BOOT magic: {boot_magic}")

        if boot_magic == b'BOOT':
            # 解析 BOOT section
            # BOOT header: magic(4) + version(4) + ...
            boot_version = struct.unpack_from('<I', header, 0x6A)[0]
            print(f"BOOT 版本: {boot_version}")

            # BOOT section 后是 loader 信息
            # 在 0xD0 处有 UTF-16LE 字符串
            f.seek(0xD0)
            boot_data = f.read(256)
            # 尝试解析 UTF-16LE 字符串
            try:
                loader_name = boot_data.split(b'\x00\x00')[0].decode('utf-16-le')
                print(f"Loader: {loader_name}")
            except:
                pass

        # 分区表在 BOOT section 之后
        # 扫描整个文件找分区名
        print()
        print("扫描分区...")

        # Rockchip 新格式分区表在 offset 0x100 附近
        # 每个分区记录: name(32B UTF-16LE) + offset(4B) + size(4B)
        for offset in range(0x100, 0x1000, 32):
            f.seek(offset)
            record = f.read(32)
            if len(record) < 32:
                break

            # 尝试 UTF-16LE 解析
            try:
                name = record[0:32].split(b'\x00\x00')[0].decode('utf-16-le')
            except:
                continue

            if not name or len(name) < 2 or len(name) > 28:
                continue

            # 后面是 offset 和 size
            off_size = f.read(8)
            if len(off_size) < 8:
                break

            part_offset = struct.unpack_from('<I', off_size, 0)[0]
            part_size = struct.unpack_from('<I', off_size, 4)[0]

            if part_offset > 0 and part_size > 0 and part_size < os.path.getsize(filepath):
                print(f"  {name:20s} offset=0x{part_offset:08x} size=0x{part_size:08x} ({part_size/1024/1024:.1f}MB)")

    return


if __name__ == '__main__':
    filepath = sys.argv[1] if len(sys.argv) > 1 else 'D:/Myfiles/RK3399/IP12/FW/extracted/rk3399-elan-itp12-20250913.18_update.img'
    parse_rkfw_new(filepath)

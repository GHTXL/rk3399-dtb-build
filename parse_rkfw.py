#!/usr/bin/env python3
"""
Rockchip update.img 解析器
正确解析 Rockchip firmware 格式
参考: https://github.com/rockchip-linux/rkdeveloptool
"""

import struct
import sys
import os

def parse_rkfw(filepath):
    """解析 Rockchip firmware header"""
    with open(filepath, 'rb') as f:
        # 读取 header (前 256 字节)
        header = f.read(256)

        # 检查 magic
        magic = header[0:3]
        if magic != b'RKF':
            print(f"不是 Rockchip firmware: magic={magic}")
            return None

        # 版本
        version = struct.unpack_from('<I', header, 0x0C)[0]
        print(f"固件版本: {version}")

        # 分区表起始位置
        # Rockchip 格式: header 后是分区表
        # 每个分区记录 32 字节
        # 格式: name(12B) + offset(4B) + size(4B) + ...

        # 读取分区表
        # 分区表在 offset 0x40 开始
        f.seek(0x40)

        partitions = []
        for i in range(64):  # 最多 64 个分区
            record = f.read(32)
            if len(record) < 32:
                break

            # 分区名 (12 bytes, ASCII, null-terminated)
            name = record[0:12].split(b'\x00')[0].decode('ascii', errors='replace')

            # 偏移和大小
            offset = struct.unpack_from('<I', record, 12)[0]
            size = struct.unpack_from('<I', record, 16)[0]

            if name and offset > 0 and size > 0:
                partitions.append({
                    'name': name,
                    'offset': offset,
                    'size': size,
                })
                print(f"  [{i:2d}] {name:12s} offset=0x{offset:08x} size=0x{size:08x} ({size/1024/1024:.1f}MB)")

        return partitions


if __name__ == '__main__':
    filepath = sys.argv[1] if len(sys.argv) > 1 else '/d/Myfiles/RK3399/IP12/FW/extracted/rk3399-elan-itp12-20250913.18_update.img'

    print(f"解析: {filepath}")
    print(f"文件大小: {os.path.getsize(filepath)/1024/1024/1024:.2f} GB")
    print()

    partitions = parse_rkfw(filepath)

    if partitions:
        print(f"\n共 {len(partitions)} 个分区")
        total = sum(p['size'] for p in partitions)
        print(f"总分区数据: {total/1024/1024/1024:.2f} GB")

#!/usr/bin/env python3
"""
Rockchip update.img 解包工具
从 update.img 中提取各个分区镜像
格式参考：https://github.com/rockchip-linux/rkdeveloptool
"""

import struct
import sys
import os

def parse_rkfw_header(data):
    """解析 Rockchip firmware header"""
    # RKFW magic: "RKF" at offset 0
    magic = data[0:3]
    if magic != b'RKF':
        print(f"不是 Rockchip firmware，magic={magic}")
        return None

    # 主 header 在 offset 0
    # 结构参考 rkdeveloptool
    header = {
        'magic': magic,
        'version': struct.unpack_from('<I', data, 0x0C)[0],
        'num_partitions': struct.unpack_from('<I', data, 0x10)[0],
    }

    print(f"版本: {header['version']}")
    print(f"分区数: {header['num_partitions']}")

    # 分区表在 header 之后
    # 每个分区记录 32 字节
    # 格式：name(16) + offset(4) + size(4) + ...
    partitions = []
    table_offset = 0x40  # 分区表起始偏移

    for i in range(header['num_partitions']):
        base = table_offset + i * 32
        if base + 32 > len(data):
            break

        # 分区名 (16 bytes, UTF-16LE, null-terminated)
        name_raw = data[base:base+16]
        try:
            name = name_raw.decode('utf-16-le').rstrip('\x00')
        except:
            name = name_raw.decode('latin-1').rstrip('\x00')

        # 偏移和大小
        offset = struct.unpack_from('<I', data, base + 16)[0]
        size = struct.unpack_from('<I', data, base + 20)[0]

        if name and offset and size:
            partitions.append({
                'name': name,
                'offset': offset,
                'size': size,
            })
            print(f"  分区 {i}: {name:20s} offset=0x{offset:08x} size=0x{size:08x} ({size/1024/1024:.1f}MB)")

    return partitions


def extract_partitions(input_file, output_dir):
    """提取所有分区"""
    print(f"读取: {input_file}")
    with open(input_file, 'rb') as f:
        data = f.read()

    print(f"文件大小: {len(data)} bytes ({len(data)/1024/1024/1024:.2f} GB)")

    partitions = parse_rkfw_header(data)
    if not partitions:
        print("解析失败")
        return

    os.makedirs(output_dir, exist_ok=True)

    for p in partitions:
        out_path = os.path.join(output_dir, f"{p['name']}.img")
        print(f"提取: {p['name']} → {out_path}")

        with open(input_file, 'rb') as f:
            f.seek(p['offset'])
            part_data = f.read(p['size'])

        with open(out_path, 'wb') as f:
            f.write(part_data)

        print(f"  完成: {len(part_data)} bytes ({len(part_data)/1024/1024:.1f}MB)")

    print(f"\n全部提取完成，输出目录: {output_dir}")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("用法: python unpack_rkfw.py <update.img> [output_dir]")
        sys.exit(1)

    input_file = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else 'extracted_partitions'

    extract_partitions(input_file, output_dir)

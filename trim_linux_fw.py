#!/usr/bin/env python3
"""
Linux 20250913 固件精简工具
扫描固件，识别有效分区，删除冗余数据，重新打包
"""

import struct
import os
import sys

def scan_ext4_partitions(data):
    """扫描 ext4 filesystem 分区"""
    partitions = []
    for i in range(0, len(data) - 0x440, 4096):
        magic_pos = i + 0x438
        if magic_pos + 2 <= len(data):
            val = struct.unpack_from('<H', data, magic_pos)[0]
            if val == 0xEF53:
                # 读取 superblock 信息
                block_size = 1024 << struct.unpack_from('<I', data, i+24)[0]
                block_count = struct.unpack_from('<I', data, i+4)[0]
                size = block_count * block_size
                partitions.append({
                    'offset': i,
                    'size': size,
                    'type': 'ext4',
                })
    return partitions

def scan_firmware(filepath):
    """扫描固件，识别分区"""
    print(f'扫描: {filepath}')
    print(f'大小: {os.path.getsize(filepath)/1024/1024/1024:.2f} GB')
    print()

    with open(filepath, 'rb') as f:
        data = f.read()

    # 1. 扫描 ext4 分区
    print('=== ext4 分区 ===')
    ext4_parts = scan_ext4_partitions(data)
    for p in ext4_parts:
        print(f'  offset=0x{p["offset"]:08x} ({p["offset"]/1024/1024:.1f}MB) size={p["size"]/1024/1024:.1f}MB')

    # 2. 扫描 RKFW header
    print()
    print('=== RKFW Header ===')
    if data[0:3] == b'RKF':
        print('  Magic: RKF (Rockchip firmware)')
        # BOOT section at 0x66
        if data[0x66:0x6A] == b'BOOT':
            print('  BOOT section found')
            # Loader name at 0xD0 (UTF-16LE)
            try:
                f.seek(0xD0)
                loader_data = f.read(64)
                loader_name = loader_data.split(b'\x00\x00')[0].decode('utf-16-le')
                print(f'  Loader: {loader_name}')
            except:
                pass

    # 3. 分析冗余
    print()
    print('=== 冗余分析 ===')
    total_size = len(data)
    ext4_total = sum(p['size'] for p in ext4_parts)
    print(f'  固件总大小: {total_size/1024/1024/1024:.2f}GB')
    print(f'  ext4 分区总大小: {ext4_total/1024/1024/1024:.2f}GB')
    print(f'  冗余数据: {(total_size - ext4_total)/1024/1024/1024:.2f}GB')
    print(f'  冗余比例: {(total_size - ext4_total)/total_size*100:.0f}%')

    return ext4_parts

def trim_firmware(input_path, output_path):
    """精简固件：保留有效分区，删除冗余"""
    print(f'精简: {input_path}')
    print(f'输出: {output_path}')
    print()

    with open(input_path, 'rb') as f:
        data = f.read()

    # 扫描 ext4 分区
    ext4_parts = scan_ext4_partitions(data)

    if not ext4_parts:
        print('未找到 ext4 分区，无法精简')
        return

    # 保留分区范围
    keep_start = min(p['offset'] for p in ext4_parts)
    keep_end = max(p['offset'] + p['size'] for p in ext4_parts)

    print(f'保留范围: 0x{keep_start:08x} - 0x{keep_end:08x}')
    print(f'保留大小: {(keep_end - keep_start)/1024/1024/1024:.2f}GB')
    print()

    # 但还需要保留 header 和 BOOT section（前面 1MB）
    # 以及 U-Boot/trust 等引导分区
    # 保守保留前 2MB + ext4 分区范围
    header_size = 2 * 1024 * 1024  # 2MB header
    actual_keep_start = 0
    actual_keep_end = max(keep_end, header_size)

    print(f'实际保留: 0x{actual_keep_start:08x} - 0x{actual_keep_end:08x}')
    print(f'实际保留大小: {actual_keep_end/1024/1024/1024:.2f}GB')
    print()

    # 写入精简后的固件
    with open(output_path, 'wb') as out:
        out.write(data[actual_keep_start:actual_keep_end])

    print(f'精简完成: {os.path.getsize(output_path)/1024/1024/1024:.2f}GB')
    print(f'节省: {(len(data) - actual_keep_end)/1024/1024/1024:.2f}GB')


if __name__ == '__main__':
    input_path = sys.argv[1] if len(sys.argv) > 1 else 'D:/Myfiles/RK3399/IP12/FW/extracted/rk3399-elan-itp12-20250913.18_update.img'
    output_path = sys.argv[2] if len(sys.argv) > 2 else 'D:/Myfiles/RK3399/WorkBuddy_DTS/rk3399-elan-itp12-trimmed.img'

    # 先扫描
    scan_firmware(input_path)

    # 再精简
    print()
    print('=' * 50)
    print('开始精简...')
    print('=' * 50)
    trim_firmware(input_path, output_path)

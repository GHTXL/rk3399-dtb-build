#!/usr/bin/env python3
"""
固件 dtb 替换工具
替换 FriendlyWrt/OpenWrt 固件中的 dtb 分区为适配 EL-ITP2-12 的版本
"""

import struct
import os
import sys

def replace_dtb(firmware_path, dtb_path, output_path):
    """替换固件中的 dtb 分区"""

    # dtb 分区信息（从 GPT 解析得到）
    DTB_OFFSET = 0x01400000  # 20MB
    DTB_SIZE = 4 * 1024 * 1024  # 4MB

    print('固件: {}'.format(firmware_path))
    print('DTB: {}'.format(dtb_path))
    print('输出: {}'.format(output_path))
    print('DTB 分区: offset=0x{:08x} size={}MB'.format(DTB_OFFSET, DTB_SIZE//1048576))
    print()

    # 读取固件
    with open(firmware_path, 'rb') as f:
        firmware_data = bytearray(f.read())

    print('固件大小: {} bytes ({:.2f}GB)'.format(len(firmware_data), len(firmware_data)/1024**3))

    # 读取新 dtb
    with open(dtb_path, 'rb') as f:
        new_dtb = f.read()

    print('新 DTB 大小: {} bytes'.format(len(new_dtb)))

    # 填充到分区大小
    if len(new_dtb) > DTB_SIZE:
        print('错误: DTB 大于分区大小!')
        return False

    new_dtb_padded = new_dtb + b'\x00' * (DTB_SIZE - len(new_dtb))

    # 替换
    firmware_data[DTB_OFFSET:DTB_OFFSET + DTB_SIZE] = new_dtb_padded

    # 写入
    with open(output_path, 'wb') as f:
        f.write(firmware_data)

    print()
    print('替换完成!')
    print('输出大小: {} bytes ({:.2f}GB)'.format(len(firmware_data), len(firmware_data)/1024**3))
    return True


if __name__ == '__main__':
    if len(sys.argv) < 4:
        print('用法: python replace_dtb.py <固件.img> <新dtb.dtb> <输出.img>')
        sys.exit(1)

    replace_dtb(sys.argv[1], sys.argv[2], sys.argv[3])

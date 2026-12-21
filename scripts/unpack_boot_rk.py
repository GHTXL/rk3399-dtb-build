#!/usr/bin/env python3
"""
unpack_boot_rk.py - Rockchip boot.img 解包工具
用途：解包 Rockchip 格式 boot.img（ANDROID! 或 KRNL），提取 kernel + DTB
用法：
  python unpack_boot_rk.py boot.img [--output 输出目录]
  python unpack_boot_rk.py boot.img -o extracted/
输出：
  - kernel.img（如存在）
  - dtb / dtbo.img（如存在）
  - ramdisk.img（如存在）
  - DTB 偏移、大小、校验结果
"""
import os, sys, struct, argparse, json, gzip
from pathlib import Path

ANDROID_MAGIC = b'ANDROID!'
DTB_MAGIC_LE = 0xd00dfeed  # little-endian scan
DTB_MAGIC_BE = 0xd00dfeed  # big-endian (DTB header is BE)

def parse_android_header(data):
    """解析标准 Android boot.img header"""
    if data[0:8] != ANDROID_MAGIC:
        return None
    kernel_size = struct.unpack_from('<I', data, 8)[0]
    ramdisk_size = struct.unpack_from('<I', data, 12)[0]
    second_size = struct.unpack_from('<I', data, 16)[0]
    page_size = struct.unpack_from('<I', data, 20)[0]
    dtb_size = struct.unpack_from('<I', data, 40)[0] if len(data) > 44 else 0
    return {
        'format': 'ANDROID!',
        'kernel_size': kernel_size,
        'ramdisk_size': ramdisk_size,
        'second_size': second_size,
        'page_size': page_size,
        'dtb_size': dtb_size,
        'header_size': 2048
    }

def parse_rk_header(data):
    """解析 Rockchip KRNL header"""
    if data[0:4] != b'KRNL':
        return None
    # Rockchip KRNL: magic(4) + version(4) + kernel_size(4) + ... + dtb_size(4)
    version = struct.unpack_from('<I', data, 4)[0]
    kernel_size = struct.unpack_from('<I', data, 8)[0]
    # DTB size at offset 16 (common Rockchip format)
    dtb_size = struct.unpack_from('<I', data, 16)[0] if len(data) > 20 else 0
    return {
        'format': 'KRNL (Rockchip)',
        'version': version,
        'kernel_size': kernel_size,
        'dtb_size': dtb_size,
    }

def scan_dtb_be(data, start=0):
    """扫描大端 DTB magic (0xd00dfeed)"""
    results = []
    for i in range(start, len(data) - 8, 4):
        # Big-endian DTB magic: d0 0d fe ed
        if data[i:i+4] == b'\xd0\x0d\xfe\xed':
            sz = struct.unpack_from('>I', data, i+4)[0]
            if sz > 0 and sz < len(data) - i and sz > 50:
                results.append({
                    'offset': i,
                    'offset_hex': f'0x{i:08x}',
                    'size': sz,
                    'size_kb': round(sz/1024, 1)
                })
    return results

def scan_dtb_le(data, start=0):
    """扫描小端 DTB magic (0xd00dfeed)"""
    results = []
    for i in range(start, len(data) - 8, 4):
        val = struct.unpack_from('<I', data, i)[0]
        if val == DTB_MAGIC_LE:
            sz = struct.unpack_from('<I', data, i+4)[0]
            if sz > 0 and sz < len(data) - i and sz > 100:
                results.append({
                    'offset': i,
                    'offset_hex': f'0x{i:08x}',
                    'size': sz,
                    'size_kb': round(sz/1024, 1)
                })
    return results

def unpack_boot(filepath, output_dir=None):
    """解包 boot.img"""
    result = {'file': os.path.basename(filepath), 'size': os.path.getsize(filepath)}

    with open(filepath, 'rb') as f:
        data = f.read()

    # 解析 header
    header = parse_android_header(data)
    if header:
        result['header'] = header
        result['format'] = 'ANDROID!'
        # 标准 Android: DTB 在末尾
        if header['dtb_size'] > 0:
            dtb_offset = 2048 + ((header['kernel_size'] + header['page_size'] - 1) // header['page_size']) * header['page_size']
            dtb_offset += ((header['ramdisk_size'] + header['page_size'] - 1) // header['page_size']) * header['page_size']
            dtb_offset += ((header['second_size'] + header['page_size'] - 1) // header['page_size']) * header['page_size']
            result['dtb_offset'] = dtb_offset
            result['dtb_size'] = header['dtb_size']
    else:
        rk_header = parse_rk_header(data)
        if rk_header:
            result['header'] = rk_header
            result['format'] = 'KRNL'
        else:
            result['format'] = 'unknown'

    # 扫描 DTB (both BE and LE)
    result['dtb_be'] = scan_dtb_be(data)
    result['dtb_le'] = scan_dtb_le(data)

    # 提取文件
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

        # 提取 DTB (BE, first match)
        if result['dtb_be']:
            dtb = result['dtb_be'][0]
            out = os.path.join(output_dir, 'dtb.dtb')
            with open(out, 'wb') as f:
                f.write(data[dtb['offset']:dtb['offset']+dtb['size']])
            result['extracted'] = result.get('extracted', [])
            result['extracted'].append({'file': 'dtb.dtb', 'offset': dtb['offset'], 'size': dtb['size']})

        # 提取 DTB (LE, first match)
        if not result['dtb_be'] and result['dtb_le']:
            dtb = result['dtb_le'][0]
            out = os.path.join(output_dir, 'dtb.dtb')
            with open(out, 'wb') as f:
                f.write(data[dtb['offset']:dtb['offset']+dtb['size']])
            result['extracted'] = result.get('extracted', [])
            result['extracted'].append({'file': 'dtb.dtb', 'offset': dtb['offset'], 'size': dtb['size']})

        # 提取 kernel (KRNL format)
        if result['format'] == 'KRNL':
            kernel_size = result['header']['kernel_size']
            out = os.path.join(output_dir, 'kernel.bin')
            with open(out, 'wb') as f:
                f.write(data[:kernel_size])
            result['extracted'].append({'file': 'kernel.bin', 'size': kernel_size})

    return result

def main():
    parser = argparse.ArgumentParser(description='Rockchip boot.img 解包')
    parser.add_argument('file', help='boot.img 文件')
    parser.add_argument('--output', '-o', help='输出目录')
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f'❌ 文件不存在: {args.file}')
        return

    print(f'解包: {args.file}')
    print(f'大小: {os.path.getsize(args.file)/1048576:.1f}MB')
    print()

    result = unpack_boot(args.file, args.output)

    fmt = result.get('format', 'unknown')
    print('格式:', fmt)
    if 'header' in result:
        h = result['header']
        for k, v in h.items():
            if isinstance(v, int) and v > 1024:
                print('  {}: {:.1f}MB'.format(k, v/1024/1024))
            else:
                print('  {}: {}'.format(k, v))

    print()
    if result.get('dtb_be'):
        print('DTB (big-endian, {} 个):'.format(len(result['dtb_be'])))
        for d in result['dtb_be']:
            print('  offset={} ({:.2f}MB), size={}KB'.format(d['offset_hex'], d['offset']/1048576, d['size_kb']))
    elif result.get('dtb_le'):
        print('DTB (little-endian, {} 个):'.format(len(result['dtb_le'])))
        for d in result['dtb_le']:
            print('  offset={} ({:.2f}MB), size={}KB'.format(d['offset_hex'], d['offset']/1048576, d['size_kb']))
    else:
        print('DTB: 未找到')

    if result.get('extracted'):
        print()
        print('已提取:')
        for e in result['extracted']:
            print('  {}: offset={}, size={}'.format(e['file'], e.get('offset', 'N/A'), e['size']))

    # JSON
    out_json = args.output + '/unpack_result.json' if args.output else 'unpack_result.json'
    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f'\nJSON: {out_json}')

if __name__ == '__main__':
    main()

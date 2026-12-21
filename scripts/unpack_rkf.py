#!/usr/bin/env python3
"""
unpack_rkf.py - RKF 整包解包工具
用途：解包 Rockchip update.img (RKF格式) → 提取 boot.img / dtb / 分区信息
用法：
  python unpack_rkf.py <update.img> [--output 输出目录]
  python unpack_rkf.py firmware.img --output extracted/
输出：
  - boot.img（如存在）
  - dtb / dtbo.img（如存在）
  - 分区表摘要（JSON）
  - 各分区文件列表
"""
import os, sys, struct, argparse, json
from pathlib import Path

ANDROID_MAGIC = b'ANDROID!'
DTB_MAGIC = 0xd00dfeed
RKF_MAGIC = b'RKFW'

def scan_partition_table(filepath):
    """扫描 RKF 固件中的分区表（parameter.txt 或 GPT）"""
    partitions = []
    try:
        with open(filepath, 'rb') as f:
            # 1. 尝试找 parameter.txt 内容（含 FIRMWARE_VER 等关键字）
            data = f.read(64 * 1024)
            text = data.decode('latin-1', errors='replace')
            if 'FIRMWARE_VER' in text or 'MACHINE_MODEL' in text:
                # 解析 parameter.txt 格式
                for line in text.split('\n'):
                    if line.startswith('CMDLINE:') and 'mtdparts' in line:
                        # 解析 mtdparts
                        parts_str = line.split('mtdparts=')[1].split(',')[-1] if 'mtdparts=' in line else ''
                        # 格式: rk29xxnand:0x00002000@0x00002000(uboot),...
                        if ':' in parts_str:
                            parts_str = parts_str.split(':', 1)[1]
                        for p in parts_str.split(','):
                            p = p.strip()
                            if '@' in p:
                                sz = p.split('@')[0].strip()
                                st = p.split('@')[1].strip().rstrip(')')
                                name = st.split('(')[-1].rstrip(')') if '(' in st else st
                                try:
                                    partitions.append({
                                        'name': name,
                                        'size': int(sz, 16),
                                        'start': int(st.split('(')[0].strip(), 16) if '(' in st else 0,
                                        'size_mb': round(int(sz, 16) / 1048576, 1)
                                    })
                                except:
                                    pass
    except:
        pass
    return partitions

def scan_gpt(filepath):
    """扫描 GPT 分区表"""
    partitions = []
    try:
        with open(filepath, 'rb') as f:
            f.seek(512)
            if f.read(8) != b'EFI PART':
                return partitions
            f.seek(1024)
            for i in range(128):
                entry = f.read(128)
                if len(entry) < 128 or entry == b'\x00' * 128:
                    continue
                first_lba = struct.unpack_from('<Q', entry, 32)[0]
                last_lba = struct.unpack_from('<Q', entry, 40)[0]
                name = entry[56:128].split(b'\x00\x00')[0].decode('utf-16-le', errors='replace')
                if name:
                    size = (last_lba - first_lba + 1) * 512
                    partitions.append({
                        'name': name,
                        'start': first_lba * 512,
                        'size': size,
                        'size_mb': round(size / 1048576, 1)
                    })
    except:
        pass
    return partitions

def find_android_boot_imgs(filepath, max_count=10):
    """扫描 ANDROID! magic 位置（boot.img / recovery.img）"""
    results = []
    try:
        with open(filepath, 'rb') as f:
            chunk_size = 100 * 1024 * 1024  # 100MB chunks
            offset = 0
            while True:
                data = f.read(chunk_size)
                if not data:
                    break
                for i in range(0, len(data) - 8, 4096):
                    if data[i:i+8] == ANDROID_MAGIC:
                        kernel_sz = struct.unpack_from('<I', data, i+8)[0]
                        ramdisk_sz = struct.unpack_from('<I', data, i+12)[0]
                        total = 2048 + kernel_sz + ramdisk_sz
                        results.append({
                            'offset': offset + i,
                            'offset_mb': round((offset + i) / 1048576, 1),
                            'type': 'boot.img' if kernel_sz < 100*1024*1024 else 'unknown',
                            'kernel_size': kernel_sz,
                            'ramdisk_size': ramdisk_sz,
                            'total_size': total
                        })
                        if len(results) >= max_count:
                            return results
                offset += len(data)
    except:
        pass
    return results

def find_dtb_positions(filepath, max_count=10):
    """扫描 DTB magic 位置（0xd00dfeed）"""
    results = []
    try:
        with open(filepath, 'rb') as f:
            chunk_size = 100 * 1024 * 1024
            offset = 0
            while True:
                data = f.read(chunk_size)
                if not data:
                    break
                for i in range(0, len(data) - 8, 4):
                    val = struct.unpack_from('<I', data, i)[0]
                    if val == DTB_MAGIC:
                        sz = struct.unpack_from('<I', data, i+4)[0]
                        if sz > 0 and sz < len(data) - i and sz > 100:
                            results.append({
                                        'offset': offset + i,
                                        'offset_mb': round((offset + i) / 1048576, 1),
                                        'size': sz,
                                        'size_kb': round(sz / 1024, 1)
                                    })
                            if len(results) >= max_count:
                                return results
                offset += len(data)
    except:
        pass
    return results

def extract_file(filepath, offset, size, output_path):
    """从固件中提取指定偏移的文件"""
    try:
        with open(filepath, 'rb') as f:
            f.seek(offset)
            data = f.read(size)
        with open(output_path, 'wb') as f:
            f.write(data)
        return True
    except:
        return False

def unpack_rkf(filepath, output_dir=None):
    """解包 RKF 固件"""
    result = {
        'file': os.path.basename(filepath),
        'size': os.path.getsize(filepath),
        'size_h': f"{os.path.getsize(filepath)/1048576:.1f}MB" if os.path.getsize(filepath) < 1073741824 else f"{os.path.getsize(filepath)/1073741824:.2f}GB",
        'magic': 'unknown',
        'partitions': [],
        'boot_imgs': [],
        'dtb_positions': [],
        'extracted': []
    }

    # 读取头部
    with open(filepath, 'rb') as f:
        header = f.read(16)
    if header[0:4] == RKF_MAGIC or header[0:3] == b'RKF':
        result['magic'] = 'RKF'
    elif header[0:8] == ANDROID_MAGIC:
        result['magic'] = 'ANDROID! (boot.img)'
    else:
        result['magic'] = 'unknown'

    # 扫描分区表
    result['partitions'] = scan_partition_table(filepath)
    if not result['partitions']:
            result['partitions'] = scan_gpt(filepath)

    # 扫描 boot.img
    result['boot_imgs'] = find_android_boot_imgs(filepath)

    # 扫描 DTB
    result['dtb_positions'] = find_dtb_positions(filepath)

    # 提取文件
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        # 提取 boot.img（第一个 ANDROID! 位置）
        if result['boot_imgs']:
            bi = result['boot_imgs'][0]
            out = os.path.join(output_dir, 'boot.img')
            if extract_file(filepath, bi['offset'], bi['total_size'], out):
                result['extracted'].append({'file': 'boot.img', 'offset': bi['offset'], 'size': bi['total_size']})

        # 提取 DTB（第一个 DTB 位置）
        if result['dtb_positions']:
            dtb = result['dtb_positions'][0]
            out = os.path.join(output_dir, 'extracted.dtb')
            if extract_file(filepath, dtb['offset'], dtb['size'], out):
                    result['extracted'].append({'file': 'extracted.dtb', 'offset': dtb['offset'], 'size': dtb['size']})

    return result

def main():
    parser = argparse.ArgumentParser(description='RKF 整包解包')
    parser.add_argument('file', help='RKF update.img 文件')
    parser.add_argument('--output', '-o', help='输出目录')
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"❌ 文件不存在: {args.file}")
        return

    print(f"解包: {args.file}")
    print(f"大小: {os.path.getsize(args.file)/1048576:.1f}MB")
    print()

    result = unpack_rkf(args.file, args.output)

    print(f"Magic: {result['magic']}")
    print()

    if result['partitions']:
        print(f"分区表 ({len(result['partitions'])} 个):")
        for p in result['partitions']:
            print(f"  {p['name']:15s} start=0x{p['start']:08x} size={p['size_mb']}MB")
    else:
        print("分区表: 未找到")

    print()
    if result['boot_imgs']:
        print(f"boot.img 位置 ({len(result['boot_imgs'])} 个):")
        for bi in result['boot_imgs']:
            print(f"  offset={bi['offset_mb']}MB kernel={bi['kernel_size']/1024/1024:.1f}MB ramdisk={bi['ramdisk_size']/1024/1024:.1f}MB")
    else:
        print("boot.img: 未找到")

    print()
    if result['dtb_positions']:
        print(f"DTB 位置 ({len(result['dtb_positions'])} 个):")
        for dtb in result['dtb_positions']:
            print(f"  offset={dtb['offset_mb']}MB size={dtb['size_kb']}KB")
    else:
        print("DTB: 未找到")

    if result['extracted']:
        print()
        print("已提取:")
        for e in result['extracted']:
            print(f"  {e['file']}: offset={e['offset']} size={e['size']}")

    # 保存 JSON
    json_path = args.output + '/unpack_result.json' if args.output else 'unpack_result.json'
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\nJSON 结果: {json_path}")

if __name__ == '__main__':
    main()

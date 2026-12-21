#!/usr/bin/env python3
"""
verify_rkf.py - 大文件分段扫描工具
用途：分段扫描大文件（RKF 整包/整盘镜像），搜索 ANDROID!、RKF、DTB 魔数
      不一次性读入内存，支持 5.4GB+ 大文件
用法：
  python verify_rkf.py <固件文件> [--chunk 100MB] [--max-dtb 10] [--output log]
  python verify_rkf.py firmware.img --chunk 200 --max-dtb 5
输出：
  - ANDROID! magic 位置列表（boot.img/recovery.img）
  - RKF magic 位置
  - DTB magic (0xd00dfeed) 位置列表
  - 偏移和大小
"""
import os, sys, struct, argparse, json

ANDROID_MAGIC = b'ANDROID!'
DTB_MAGIC = 0xd00dfeed
RKF_MAGIC = b'RKFW'
EXT4_MAGIC = 0xEF53
SQUASHFS_MAGIC = b'hsqs'

def scan_file(filepath, chunk_size=100*1024*1024, max_dtb=10, max_android=20):
    """分段扫描大文件，不一次性读入内存"""
    result = {
        'file': os.path.basename(filepath),
        'size': os.path.getsize(filepath),
        'size_h': f"{os.path.getsize(filepath)/1048576:.1f}MB" if os.path.getsize(filepath) < 1073741824 else f"{os.path.getsize(filepath)/1073741824:.2f}GB",
        'android_magic': [],
        'rkf_magic': [],
        'dtb_magic': [],
        'ext4_magic': [],
        'squashfs_magic': [],
        'errors': []
    }

    try:
        with open(filepath, 'rb') as f:
            offset = 0
            chunk_num = 0
            while True:
                data = f.read(chunk_size)
                if not data:
                    break

                chunk_num += 1
                print(f"  扫描块 {chunk_num}: offset={offset/1048576:.0f}MB, 已读={len(data)/1048576:.0f}MB", flush=True)

                # 扫描 ANDROID! magic (8字节对齐)
                for i in range(0, len(data) - 8, 4096):
                    if data[i:i+8] == ANDROID_MAGIC:
                        kernel_sz = struct.unpack_from('<I', data, i+8)[0]
                        ramdisk_sz = struct.unpack_from('<I', data, i+12)[0]
                        total = 2048 + kernel_sz + ramdisk_sz
                        entry = {
                            'offset': offset + i,
                            'offset_mb': round((offset + i) / 1048576, 1),
                            'kernel_size': kernel_sz,
                            'ramdisk_size': ramdisk_sz,
                            'total_size': total
                        }
                        result['android_magic'].append(entry)
                        if len(result['android_magic']) >= max_android:
                            pass  # 继续扫描但不再添加

                # 扫描 RKF magic
                for i in range(0, len(data) - 4, 4096):
                    if data[i:i+4] == RKF_MAGIC:
                        result['rkf_magic'].append({
                            'offset': offset + i,
                            'offset_mb': round((offset + i) / 1048576, 1)
                        })

                # 扫描 DTB magic (4字节对齐)
                for i in range(0, len(data) - 8, 4):
                    val = struct.unpack_from('<I', data, i)[0]
                    if val == DTB_MAGIC:
                        sz = struct.unpack_from('<I', data, i+4)[0]
                        if sz > 0 and sz < len(data) - i and sz > 100:
                            result['dtb_magic'].append({
                                'offset': offset + i,
                                'offset_mb': round((offset + i) / 1048576, 1),
                                'size': sz,
                                'size_kb': round(sz / 1024, 1)
                            })
                            if len(result['dtb_magic']) >= max_dtb:
                                pass

                # 扫描 ext4 magic (superblock offset 0x438)
                for i in range(0, len(data) - 0x440, 4096):
                    magic_pos = i + 0x438
                    if magic_pos + 2 <= len(data):
                        val = struct.unpack_from('<H', data, magic_pos)[0]
                        if val == EXT4_MAGIC:
                            result['ext4_magic'].append({
                                'offset': offset + i,
                                'offset_mb': round((offset + i) / 1048576, 1)
                            })

                # 扫描 squashfs magic
                for i in range(0, len(data) - 4, 4096):
                    if data[i:i+4] == SQUASHFS_MAGIC:
                        result['squashfs_magic'].append({
                            'offset': offset + i,
                            'offset_mb': round((offset + i) / 1048576, 1)
                        })

                offset += len(data)

    except Exception as e:
        result['errors'].append(str(e))

    return result

def main():
    parser = argparse.ArgumentParser(description='大文件分段扫描')
    parser.add_argument('file', help='固件文件')
    parser.add_argument('--chunk', type=int, default=100, help='块大小(MB)，默认100MB')
    parser.add_argument('--max-dtb', type=int, default=10, help='最大DTB位置数')
    parser.add_argument('--max-android', type=int, default=20, help='最大ANDROID!位置数')
    parser.add_argument('--output', '-o', help='JSON输出文件')
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"❌ 文件不存在: {args.file}")
        return

    chunk_size = args.chunk * 1024 * 1024
    print(f"扫描: {args.file}")
    print(f"大小: {os.path.getsize(args.file)/1048576:.1f}MB")
    print(f"块大小: {args.chunk}MB")
    print()

    result = scan_file(args.file, chunk_size, args.max_dtb, args.max_android)

    # 输出结果
    print()
    print("=" * 60)
    print("扫描结果")
    print("=" * 60)

    print(f"\n文件: {result['file']}")
    print(f"大小: {result['size_h']}")

    if result['rkf_magic']:
        print(f"\nRKF magic ({len(result['rkf_magic'])} 个):")
        for r in result['rkf_magic']:
            print(f"  offset={r['offset_mb']}MB")

    if result['android_magic']:
        print(f"\nANDROID! magic ({len(result['android_magic'])} 个):")
        for a in result['android_magic']:
            print(f"  offset={a['offset_mb']}MB kernel={a['kernel_size']/1024/1024:.1f}MB ramdisk={a['ramdisk_size']/1024/1024:.1f}MB total={a['total_size']/1024/1024:.1f}MB")

    if result['dtb_magic']:
        print(f"\nDTB magic ({len(result['dtb_magic'])} 个):")
        for d in result['dtb_magic']:
            print(f"  offset={d['offset_mb']}MB size={d['size_kb']}KB")
    else:
        print(f"\nDTB magic: 未找到")

    if result['ext4_magic']:
        print(f"\next4 filesystem ({len(result['ext4_magic'])} 个):")
        for e in result['ext4_magic'][:10]:
            print(f"  offset={e['offset_mb']}MB")
        if len(result['ext4_magic']) > 10:
            print(f"  ... 共 {len(result['ext4_magic'])} 个")

    if result['squashfs_magic']:
        print(f"\nsquashfs ({len(result['squashfs_magic'])} 个):")
        for s in result['squashfs_magic'][:5]:
            print(f"  offset={s['offset_mb']}MB")

    if result['errors']:
        print(f"\n错误: {result['errors']}")

    # 保存 JSON
    out = args.output or 'verify_result.json'
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\nJSON 结果: {out}")

if __name__ == '__main__':
    main()

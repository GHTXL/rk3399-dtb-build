#!/usr/bin/env python3
"""
parse_fw.py - RK3399 固件解析工具
用途：解析固件分区表、boot.img 结构、DTB 位置、rootfs 格式
用法：python parse_fw.py <固件路径> [--output log文件]
输出：结构化 JSON 摘要
"""
import os, sys, struct, gzip, argparse, json
from pathlib import Path

ANDROID_MAGIC = b'ANDROID!'
DTB_MAGIC = 0xd00dfeed
RKF_MAGIC = b'RKFW'
EXT4_MAGIC = 0xEF53
SQUASHFS_MAGIC = b'hsqs'

def parse_size(size_str):
    """解析 '0x00100000@0x00002000(boot)' 格式"""
    parts = size_str.strip().split('@')
    if len(parts) != 2:
        return None, None
    size_hex, start_hex = parts[0], parts[1].split('(')[0]
    return int(start_hex, 16), int(size_hex, 16)

def parse_parameter_txt(filepath):
    """解析 parameter.txt 分区表"""
    partitions = []
    if not os.path.exists(filepath):
        return partitions
    with open(filepath, 'r', errors='replace') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            parts = line.split(',')
            if len(parts) >= 2:
                name = parts[0].strip()
                size_info = parts[1].strip()
                start, size = parse_size(size_info)
                if start is not None:
                    partitions.append({
                        'name': name,
                        'start': start,
                        'size': size,
                        'size_mb': round(size / 1048576, 1)
                    })
    return partitions

def parse_gpt(filepath):
    """解析 GPT 分区表"""
    partitions = []
    try:
        with open(filepath, 'rb') as f:
            # GPT header at LBA 1 (offset 512)
            f.seek(512)
            header = f.read(512)
            if header[0:8] != b'EFI PART':
                return partitions
            # Partition entries at LBA 2 (offset 1024)
            f.seek(1024)
            for i in range(128):
                entry = f.read(128)
                if len(entry) < 128:
                    break
                if entry == b'\x00' * 128:
                    continue
                first_lba = struct.unpack_from('<Q', entry, 32)[0]
                last_lba = struct.unpack_from('<Q', entry, 40)[0]
                name_utf16 = entry[56:128]
                name = name_utf16.split(b'\x00\x00')[0].decode('utf-16-le', errors='replace')
                if name:
                    size = (last_lba - first_lba + 1) * 512
                    partitions.append({
                        'name': name,
                        'start': first_lba * 512,
                        'size': size,
                        'size_mb': round(size / 1048576, 1)
                    })
    except Exception:
        pass
    return partitions

def scan_dtb(data, name=''):
    """扫描 DTB magic 位置"""
    results = []
    for i in range(0, len(data) - 8, 4):
        val = struct.unpack_from('<I', data, i)[0]
        if val == DTB_MAGIC:
            sz = struct.unpack_from('<I', data, i+4)[0]
            if sz > 0 and sz < len(data) - i and sz > 100:
                results.append({
                    'offset': i,
                    'offset_mb': round(i / 1048576, 1),
                    'size': sz,
                    'size_kb': round(sz / 1024, 1)
                })
                if len(results) >= 5:
                    break
    return results

def parse_boot_img(filepath):
    """解析 Android boot.img"""
    info = {'format': 'unknown', 'kernel_size': 0, 'ramdisk_size': 0, 'dtb': []}
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
        magic = data[0:8]
        if magic == ANDROID_MAGIC:
            info['format'] = 'ANDROID!'
            kernel_size = struct.unpack_from('<I', data, 8)[0]
            ramdisk_size = struct.unpack_from('<I', data, 12)[0]
            second_size = struct.unpack_from('<I', data, 16)[0]
            page_size = struct.unpack_from('<I', data, 20)[0]
            dtb_size = struct.unpack_from('<I', data, 40)[0] if len(data) > 44 else 0
            info['kernel_size'] = kernel_size
            info['ramdisk_size'] = ramdisk_size
            info['second_size'] = second_size
            info['page_size'] = page_size
            info['dtb_size'] = dtb_size
            # 扫描 DTB
            info['dtb'] = scan_dtb(data)
        elif data[0:3] == RKF_MAGIC:
            info['format'] = 'RKF'
        else:
            info['format'] = 'raw'
            # 可能是 raw Image
            val = struct.unpack_from('<I', data, 0)[0]
            if val == 0x644d5241:  # ARM64 Image
                info['format'] = 'ARM64 Image'
    except Exception as e:
        info['error'] = str(e)
    return info

def scan_ext4(filepath):
    """扫描 ext4 filesystem"""
    try:
        with open(filepath, 'rb') as f:
            f.seek(0x438)
            magic = struct.unpack('<H', f.read(2))[0]
            if magic == EXT4_MAGIC:
                return True
    except:
        pass
    return False

def scan_squashfs(filepath):
    """扫描 squashfs"""
    try:
        with open(filepath, 'rb') as f:
            magic = f.read(4)
            if magic == SQUASHFS_MAGIC:
                return True
    except:
        pass
    return False

def detect_rootfs(filepath):
    """检测 rootfs 格式"""
    if scan_ext4(filepath):
        return 'ext4'
    if scan_squashfs(filepath):
        return 'squashfs'
    return 'unknown'

def parse_firmware(filepath, log_file=None):
    """解析单个固件"""
    result = {
        'file': filepath,
        'size_bytes': 0,
        'size_human': '',
        'type': 'unknown',
        'system': 'unknown',
        'kernel': 'unknown',
        'boot_format': 'unknown',
        'dtb_location': 'unknown',
        'has_parameter': False,
        'partitions': [],
        'boot_info': {},
        'rootfs_format': 'unknown',
        'has_uboot': False,
        'has_trust': False,
        'has_misc': False,
        'has_parameter': False,
        'gpt_match': 'unknown',
        'adapt_method': 'unknown',
        'files_to_modify': [],
        'risk': 'unknown',
        'notes': []
    }

    size = os.path.getsize(filepath)
    result['size_bytes'] = size
    result['size_human'] = f"{size/1024/1024:.1f}MB" if size < 1024*1024*1024 else f"{size/1024/1024/1024:.2f}GB"

    # 解压 gz
    actual_path = filepath
    if filepath.endswith('.gz'):
        decompressed = filepath[:-3]
        try:
            with gzip.open(filepath, 'rb') as f_in:
                with open(decompressed, 'wb') as f_out:
                    f_out.write(f_in.read())
            actual_path = decompressed
            result['notes'].append(f"解压到 {decompressed}")
        except Exception as e:
            result['notes'].append(f"解压失败: {e}")
            return result

    # 读取文件头部
    try:
        with open(actual_path, 'rb') as f:
            header = f.read(4096)
    except:
        return result

    # 判断文件类型
    if header[0:3] == RKF_MAGIC:
        result['type'] = 'update.img (RKF)'
        result['system'] = 'Android'
    elif header[0:8] == ANDROID_MAGIC:
        result['type'] = 'boot.img'
        result['system'] = 'Android'
    elif header[0:8] == b'ANDROID!':
        result['type'] = 'boot.img'
        result['system'] = 'Android'
    else:
        # 检查 GPT
        f = open(actual_path, 'rb')
        f.seek(512)
        gpt_header = f.read(8)
        f.close()
        if gpt_header == b'EFI PART':
            result['type'] = '整盘镜像 (GPT)'
            result['partitions'] = parse_gpt(actual_path)
        else:
            # 检查 ext4
            if scan_ext4(actual_path):
                result['type'] = 'rootfs镜像'
                result['system'] = 'Linux'
            else:
                result['type'] = '未知'

    # 扫描 DTB
    try:
        with open(actual_path, 'rb') as f:
            data = f.read()
        dtb_positions = scan_dtb(data)
        if dtb_positions:
            result['dtb_location'] = f"boot内 (offset {dtb_positions[0]['offset_mb']}MB)"
            result['boot_info']['dtb'] = dtb_positions[0]
    except:
        pass

    # 查找 parameter.txt
    param_path = os.path.join(os.path.dirname(filepath), 'parameter.txt')
    if not os.path.exists(param_path):
        # 尝试在同级目录查找
        for d in [os.path.dirname(filepath), os.path.dirname(filepath) + '/Image-rk3399_Android10_Elan']:
            p = os.path.join(d, 'parameter.txt')
            if os.path.exists(p):
                param_path = p
                break

    if os.path.exists(param_path):
        result['has_parameter'] = True
        result['has_parameter_file'] = True
        result['partitions'] = parse_parameter_txt(param_path)
    elif result['partitions']:  # GPT partitions already parsed
        result['has_parameter'] = False
        result['has_gpt'] = True

    # 检查 boot.img
    boot_path = os.path.join(os.path.dirname(filepath), 'boot.img')
    if os.path.exists(boot_path):
        result['boot_info'] = parse_boot_img(boot_path)
        result['boot_format'] = result['boot_info'].get('format', 'unknown')

    # 检查各分区文件
    base_dir = os.path.dirname(filepath)
    for name in ['uboot.img', 'trust.img', 'misc.img', 'parameter.txt', 'parameter.img']:
        if os.path.exists(os.path.join(base_dir, name)):
            if name == 'uboot.img':
                result['has_uboot'] = True
            elif name == 'trust.img':
                result['has_trust'] = True
            elif name == 'misc.img':
                result['has_misc'] = True
            elif name in ('parameter.txt', 'parameter.img'):
                result['has_parameter'] = True

    # rootfs 格式
    for name in ['rootfs.img', 'system.img', 'super.img']:
        p = os.path.join(base_dir, name)
        if os.path.exists(p):
            result['rootfs_format'] = detect_rootfs(p)
            break

    # 判断系统类型
    if 'friendlywrt' in filepath.lower() or 'openwrt' in filepath.lower():
        result['system'] = 'OpenWrt/FriendlyWrt'
        result['kernel'] = '6.6' if '6.6' in filepath else '6.1'
    elif 'android' in filepath.lower() or 'ANDROID!' in header[:8].decode('latin-1', errors='replace'):
        result['system'] = 'Android'
        result['kernel'] = '4.4' if 'android10' in filepath.lower() or 'android8' in filepath.lower() else '5.10'
    elif 'elan' in filepath.lower() and 'update' in filepath.lower():
        result['system'] = 'Linux'
        result['kernel'] = '4.19'

    # GPT 匹配判断
    current_gpt = {
        'uboot': 4, 'trust': 4, 'misc': 4, 'boot': 64,
        'recovery': 128, 'backup': 32, 'rootfs': 4096, 'oem': 128
    }
    if result['partitions']:
        match = True
        for p in result['partitions'][:8]:
            name = p['name'].lower()
            if name in current_gpt:
                expected = current_gpt[name]
                if abs(p['size_mb'] - expected) > expected * 0.5:
                    match = False
                    break
        result['gpt_match'] = '一致' if match else '不一致'

    # 适配方式
    if result['system'] == 'Android' and result['has_parameter']:
        result['adapt_method'] = '只替换 dtb'
        result['files_to_modify'] = ['dtb (在 boot.img 内)']
        result['risk'] = '低'
    elif 'openwrt' in filepath.lower() or 'friendlywrt' in filepath.lower():
        result['adapt_method'] = '整套刷机重写分区表'
        result['files_to_modify'] = ['parameter', 'dtb', 'boot', 'rootfs']
        result['risk'] = '高'
    elif result['system'] == 'Linux' and result['has_parameter']:
        result['adapt_method'] = '只替换 dtb'
        result['files_to_modify'] = ['dtb (在 boot.img 内)']
        result['risk'] = '低'
    else:
        result['adapt_method'] = '待分析'
        result['risk'] = '中'

    # 写入日志
    if log_file:
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(f"=== {filepath} ===\n")
            f.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n\n")

    return result

def main():
    parser = argparse.ArgumentParser(description='RK3399 固件解析')
    parser.add_argument('files', nargs='+', help='固件文件路径')
    parser.add_argument('--output', '-o', help='日志输出文件')
    args = parser.parse_args()

    log_file = args.output or 'logs/parse.log'
    os.makedirs(os.path.dirname(log_file), exist_ok=True)

    results = []
    for fw in args.files:
        print(f"解析: {fw}")
        r = parse_firmware(fw, log_file)
        results.append(r)

    # 输出 JSON 摘要
    print("\n" + "=" * 60)
    print("固件解析结果 (JSON)")
    print("=" * 60)
    print(json.dumps(results, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()

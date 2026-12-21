#!/usr/bin/env python3
"""
parse_fw_fast.py - 快速固件解析（只读头部，不读整个文件）
"""
import os, sys, struct, gzip, json, argparse
from pathlib import Path

ANDROID_MAGIC = b'ANDROID!'
DTB_MAGIC = 0xd00dfeed
RKF_MAGIC = b'RKF'
EXT4_MAGIC = 0xEF53

def parse_parameter(filepath):
    parts = []
    if not os.path.exists(filepath): return parts
    with open(filepath, 'r', errors='replace') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'): continue
            p = line.split(',')
            if len(p) >= 2:
                name = p[0].strip()
                si = p[1].strip().split('@')
                if len(si) == 2:
                    sz, st = si[0].strip(), si[1].strip().split('(')[0]
                    try:
                        parts.append({'name': name, 'start': int(st,16), 'size': int(sz,16), 'size_mb': round(int(sz,16)/1048576,1)})
                    except: pass
    return parts

def parse_gpt(filepath):
    parts = []
    try:
        with open(filepath, 'rb') as f:
            f.seek(512)
            if f.read(8) != b'EFI PART': return parts
            f.seek(1024)
            for i in range(128):
                e = f.read(128)
                if len(e) < 128 or e == b'\x00'*128: continue
                fl = struct.unpack_from('<Q', e, 32)[0]
                ll = struct.unpack_from('<Q', e, 40)[0]
                nm = e[56:128].split(b'\x00\x00')[0].decode('utf-16-le', errors='replace')
                if nm:
                    sz = (ll-fl+1)*512
                    parts.append({'name': nm, 'start': fl*512, 'size': sz, 'size_mb': round(sz/1048576,1)})
    except: pass
    return parts

def scan_dtb_chunked(filepath, chunk_size=100*1024*1024):
    """分块扫描 DTB"""
    results = []
    try:
        with open(filepath, 'rb') as f:
            offset = 0
            while True:
                data = f.read(chunk_size)
                if not data: break
                for i in range(0, len(data)-8, 4):
                    val = struct.unpack_from('<I', data, i)[0]
                    if val == DTB_MAGIC:
                        sz = struct.unpack_from('<I', data, i+4)[0]
                        if sz > 0 and sz < len(data)-i and sz > 100:
                            results.append({'offset': offset+i, 'offset_mb': round((offset+i)/1048576,1), 'size': sz})
                            if len(results) >= 3: return results
                offset += len(data)
    except: pass
    return results

def detect_ext4(filepath):
    try:
        with open(filepath, 'rb') as f:
            f.seek(0x438)
            return struct.unpack('<H', f.read(2))[0] == EXT4_MAGIC
    except: return False

def detect_squashfs(filepath):
    try:
        with open(filepath, 'rb') as f:
            return f.read(4) == b'hsqs'
    except: return False

def parse_fw(filepath, log=None):
    r = {'file': os.path.basename(filepath), 'path': filepath,
         'size': os.path.getsize(filepath), 'size_h': f"{os.path.getsize(filepath)/1048576:.1f}MB" if os.path.getsize(filepath)<1073741824 else f"{os.path.getsize(filepath)/1073741824:.2f}GB"}

    # 解压 gz
    actual = filepath
    if filepath.endswith('.gz'):
        dec = filepath[:-3]
        try:
            with gzip.open(filepath,'rb') as fi, open(dec,'wb') as fo:
                fo.write(fi.read())
            actual = dec
            r['note'] = f"解压到 {dec}"
        except Exception as e:
            r['error'] = str(e)
            return r

    # 读头部
    try:
        with open(actual, 'rb') as f:
            hdr = f.read(4096)
    except:
        return r

    # 类型判断
    if hdr[0:3] == RKF_MAGIC:
        r['type'] = 'update.img (RKF)'; r['system'] = 'Android'
    elif hdr[0:8] == ANDROID_MAGIC:
        r['type'] = 'boot.img'; r['system'] = 'Android'
    else:
        with open(actual,'rb') as f:
            f.seek(512); gpt = f.read(8)
        if gpt == b'EFI PART':
            r['type'] = '整盘镜像 (GPT)'; r['partitions'] = parse_gpt(actual)
        elif detect_ext4(actual):
            r['type'] = 'rootfs镜像'; r['system'] = 'Linux'
        else:
            r['type'] = '未知'

    # DTB 扫描
    r['dtb'] = scan_dtb_chunked(actual)
    if r['dtb']:
        r['dtb_loc'] = f"boot内 offset={r['dtb'][0]['offset_mb']}MB"

    # parameter.txt
    base = os.path.dirname(filepath)
    for d in [base, base+'/Image-rk3399_Android10_Elan', base+'/Image-rk3399_Android10']:
        p = os.path.join(d, 'parameter.txt')
        if os.path.exists(p):
            r['has_param'] = True
            r['partitions'] = parse_parameter(p)
            break

    # boot.img
    bp = os.path.join(base, 'boot.img')
    if os.path.exists(bp):
        with open(bp,'rb') as f: bdata = f.read(2048)
        if bdata[0:8] == ANDROID_MAGIC:
            r['boot_fmt'] = 'ANDROID!'
            r['kernel_sz'] = struct.unpack_from('<I', bdata, 8)[0]
            r['ramdisk_sz'] = struct.unpack_from('<I', bdata, 12)[0]

    # 分区文件检查
    for n in ['uboot.img','trust.img','misc.img','parameter.txt']:
        if os.path.exists(os.path.join(base, n)):
            r['has_'+n.replace('.img','').replace('.txt','')] = True

    # rootfs
    for n in ['rootfs.img','system.img','super.img']:
        p = os.path.join(base, n)
        if os.path.exists(p):
            r['rootfs_fmt'] = 'ext4' if detect_ext4(p) else ('squashfs' if detect_squashfs(p) else 'unknown')
            break

    # 系统判断
    fn = filepath.lower()
    if 'friendlywrt' in fn or 'openwrt' in fn:
        r['system'] = 'OpenWrt/FriendlyWrt'
        r['kernel'] = '6.6' if '6.6' in fn else '6.1'
    elif 'android' in fn:
        r['system'] = 'Android'
        r['kernel'] = '4.4' if 'android10' in fn or 'android8' in fn else '5.10'
    elif 'elan' in fn and 'update' in fn:
        r['system'] = 'Linux'; r['kernel'] = '4.19'

    # GPT 匹配
    cur = {'uboot':4,'trust':4,'misc':4,'boot':64,'recovery':128,'backup':32,'rootfs':4096,'oem':128}
    if r.get('partitions'):
        m = True
        for p in r['partitions'][:8]:
            n = p['name'].lower()
            if n in cur and abs(p['size_mb']-cur[n]) > cur[n]*0.5:
                m = False; break
        r['gpt_match'] = '一致' if m else '不一致'

    # 适配方式
    if r['system']=='Android' and r.get('has_param'):
        r['adapt'] = '只替换dtb'; r['modify'] = 'dtb(在boot.img内)'; r['risk'] = '低'
    elif 'openwrt' in fn or 'friendlywrt' in fn:
        r['adapt'] = '整套刷机重写分区表'; r['modify'] = 'parameter+dtb+boot+rootfs'; r['risk'] = '高'
    elif r['system']=='Linux' and r.get('has_param'):
        r['adapt'] = '只替换dtb'; r['modify'] = 'dtb(在boot.img内)'; r['risk'] = '低'
    else:
        r['adapt'] = '待分析'; r['modify'] = '待确认'; r['risk'] = '中'

    if log:
        with open(log,'a',encoding='utf-8') as f:
            f.write(json.dumps(r, ensure_ascii=False, indent=2)+'\n')
    return r

if __name__ == '__main__':
    files = [
        "/d/Myfiles/RK3399/IP12/DTS/DIY_RK3399_1920_1080/Image-rk3399_Android10_Elan/boot.img",
        "/d/Myfiles/RK3399/IP12/DTS/DIY_RK3399_1920_1080/Image-rk3399_Android10_Elan/parameter.txt",
        "/d/Myfiles/RK3399/IP12/DTS/DIY_RK3399_1920_1080/update-rp-rk3399-android13-edp-13.3-1920-1080-20231219-202631.img",
        "/d/Myfiles/RK3399/IP12/FW/extracted/rk3399-elan-itp12-20250913.18_update.img",
        "/d/Myfiles/RK3399/WorkBuddy_DTS/rk3399-elan-itp12-trimmed.img",
        "/d/Myfiles/RK3399/firmware-downloads/OpenWrt-nanopi-r4s-ext4-kernel6.1.img.gz",
        "/d/Myfiles/RK3399/firmware-downloads/FriendlyWrt-R4S-24.10-kernel6.6.img.gz",
        "/d/Myfiles/RK3399/firmware-downloads/FriendlyWrt-R4S-25.12-kernel6.6.img.gz",
        "/d/Myfiles/RK3399/WorkBuddy_DTS/适配结果/FriendlyWrt-24.10/FriendlyWrt-24.10.img",
    ]
    log = "logs/parse_fast.log"
    os.makedirs("logs", exist_ok=True)
    results = []
    for fw in files:
        print(f"解析: {os.path.basename(fw)}")
        r = parse_fw(fw, log)
        results.append(r)
    print("\n" + "="*60)
    print(json.dumps(results, ensure_ascii=False, indent=2))

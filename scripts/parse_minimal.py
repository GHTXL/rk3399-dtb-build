#!/usr/bin/env python3
"""极简固件解析 - 只读头部和分区表"""
import os, struct, gzip, json

ANDROID_MAGIC = b'ANDROID!'
RKF_MAGIC = b'RKF'
EXT4_MAGIC = 0xEF53

def parse_param(filepath):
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
                    try:
                        sz = int(si[0].strip(), 16)
                        st = int(si[1].strip().split('(')[0], 16)
                        parts.append({'name':name,'start':st,'size':sz,'size_mb':round(sz/1048576,1)})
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
                    parts.append({'name':nm,'start':fl*512,'size':sz,'size_mb':round(sz/1048576,1)})
    except: pass
    return parts

def scan_dtb_fast(filepath, max_bytes=500*1024*1024):
    """只扫描前 500MB"""
    results = []
    try:
        with open(filepath, 'rb') as f:
            data = f.read(max_bytes)
        for i in range(0, len(data)-8, 4):
            val = struct.unpack_from('<I', data, i)[0]
            if val == 0xd00dfeed:
                sz = struct.unpack_from('<I', data, i+4)[0]
                if sz > 0 and sz < len(data)-i and sz > 100:
                    results.append({'offset_mb':round(i/1048576,1),'size':sz})
                    if len(results) >= 3: break
    except: pass
    return results

def detect_ext4(filepath):
    try:
        with open(filepath, 'rb') as f:
            f.seek(0x438)
            return struct.unpack('<H', f.read(2))[0] == EXT4_MAGIC
    except: return False

def parse_fw(filepath):
    r = {'file': os.path.basename(filepath)}
    sz = os.path.getsize(filepath)
    r['size'] = f"{sz/1048576:.1f}MB" if sz < 1073741824 else f"{sz/1073741824:.2f}GB"

    # 解压 gz
    actual = filepath
    if filepath.endswith('.gz'):
        dec = filepath[:-3]
        if not os.path.exists(dec):
            try:
                with gzip.open(filepath,'rb') as fi, open(dec,'wb') as fo:
                    fo.write(fi.read())
                actual = dec
            except: pass
        else:
            actual = dec

    # 头部
    try:
        with open(actual, 'rb') as f:
            hdr = f.read(4096)
    except:
        r['error'] = 'cannot read'
        return r

    # 类型
    if hdr[0:3] == RKF_MAGIC:
        r['type'] = 'update.img(RKF)'; r['system'] = 'Android'
    elif hdr[0:8] == ANDROID_MAGIC:
        r['type'] = 'boot.img'; r['system'] = 'Android'
        r['kernel_sz'] = struct.unpack_from('<I', hdr, 8)[0]
        r['ramdisk_sz'] = struct.unpack_from('<I', hdr, 12)[0]
    else:
        with open(actual,'rb') as f:
            f.seek(512); gpt = f.read(8)
        if gpt == b'EFI PART':
            r['type'] = '整盘镜像(GPT)'
            r['partitions'] = parse_gpt(actual)
        elif detect_ext4(actual):
            r['type'] = 'rootfs(ext4)'; r['system'] = 'Linux'
        else:
            r['type'] = '未知'

    # DTB (只扫前500MB)
    r['dtb'] = scan_dtb_fast(actual)
    if r['dtb']:
        r['dtb_loc'] = f"offset={r['dtb'][0]['offset_mb']}MB"

    # parameter.txt
    base = os.path.dirname(filepath)
    for d in [base, base+r'\Image-rk3399_Android10_Elan', base+r'\Image-rk3399_Android10']:
        p = os.path.join(d, 'parameter.txt')
        if os.path.exists(p):
            r['has_param'] = True
            r['partitions'] = r.get('partitions', []) + parse_param(p)
            break

    # 分区文件
    for n in ['uboot.img','trust.img','misc.img']:
        if os.path.exists(os.path.join(base, n)):
            r['has_'+n.replace('.img','')] = True

    # rootfs
    for n in ['rootfs.img','system.img','super.img']:
        p = os.path.join(base, n)
        if os.path.exists(p):
            r['rootfs'] = 'ext4' if detect_ext4(p) else 'unknown'
            break

    # 系统/内核
    fn = filepath.lower()
    if 'friendlywrt' in fn or 'openwrt' in fn:
        r['system'] = 'OpenWrt/FriendlyWrt'
        r['kernel'] = '6.6' if '6.6' in fn else ('6.1' if '6.1' in fn else '未知')
    elif 'android' in fn:
        r['system'] = 'Android'
        r['kernel'] = '4.4' if 'android10' in fn or 'android8' in fn else '5.10'
    elif 'elan' in fn and 'update' in fn:
        r['system'] = 'Linux'; r['kernel'] = '4.19'

    # GPT匹配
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
        r['adapt'] = '只替换dtb'; r['risk'] = '低'
    elif 'openwrt' in fn or 'friendlywrt' in fn:
        r['adapt'] = '整套刷机重写分区表'; r['risk'] = '高'
    elif r['system']=='Linux' and r.get('has_param'):
        r['adapt'] = '只替换dtb'; r['risk'] = '低'
    else:
        r['adapt'] = '待分析'; r['risk'] = '中'

    return r

if __name__ == '__main__':
    files = [
        r'D:\Myfiles\RK3399\IP12\DTS\DIY_RK3399_1920_1080\Image-rk3399_Android10_Elan\boot.img',
        r'D:\Myfiles\RK3399\IP12\DTS\DIY_RK3399_1920_1080\Image-rk3399_Android10_Elan\parameter.txt',
        r'D:\Myfiles\RK3399\IP12\DTS\DIY_RK3399_1920_1080\update-rp-rk3399-android13-edp-13.3-1920-1080-20231219-202631.img',
        r'D:\Myfiles\RK3399\IP12\FW\extracted\rk3399-elan-itp12-20250913.18_update.img',
        r'D:\Myfiles\RK3399\WorkBuddy_DTS\rk3399-elan-itp12-trimmed.img',
        r'D:\Myfiles\RK3399\firmware-downloads\OpenWrt-nanopi-r4s-ext4-kernel6.1.img.gz',
        r'D:\Myfiles\RK3399\firmware-downloads\FriendlyWrt-R4S-24.10-kernel6.6.img.gz',
        r'D:\Myfiles\RK3399\firmware-downloads\FriendlyWrt-R4S-25.12-kernel6.6.img.gz',
        r'D:\Myfiles\RK3399\WorkBuddy_DTS\适配结果\FriendlyWrt-24.10\FriendlyWrt-24.10.img',
    ]
    os.makedirs('logs', exist_ok=True)
    results = []
    for fw in files:
        print(f'解析: {os.path.basename(fw)}')
        r = parse_fw(fw)
        results.append(r)
        # 逐个输出，不等全部完成
        print(json.dumps(r, ensure_ascii=False))
    # 保存完整日志
    with open('logs/parse_all.log', 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

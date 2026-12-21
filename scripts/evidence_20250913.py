#!/usr/bin/env python3
"""20250913 固件快速取证 - 只读头部、boot、DTB、字符串"""
import struct, os, json

FW = r"D:\Myfiles\RK3399\IP12\FW\extracted\rk3399-elan-itp12-20250913.18_update.img"

result = {}

# 1. 头部
with open(FW, 'rb') as f:
    hdr = f.read(4096)
    result['magic'] = hdr[0:8].hex()
    result['size'] = os.path.getsize(FW)

# 2. 扫描 ANDROID! magic（boot.img / recovery.img）- 只扫前 500MB
print("扫描前 500MB 找 ANDROID! magic...")
android_imgs = []
with open(FW, 'rb') as f:
    data = f.read(500*1024*1024)
    for i in range(0, len(data)-8, 4096):
        if data[i:i+8] == b'ANDROID!':
            ks = struct.unpack_from('<I', data, i+8)[0]
            rs = struct.unpack_from('<I', data, i+12)[0]
            total = 2048 + ks + rs
            android_imgs.append({
                'offset': i, 'offset_mb': round(i/1048576,1),
                'kernel_size': ks, 'ramdisk_size': rs, 'total_size': total
            })
            print(f"  ANDROID! at offset {i/1048576:.1f}MB kernel={ks/1048576:.1f}MB ramdisk={rs/1048576:.1f}MB total={total/1048576:.1f}MB")
result['android_imgs'] = android_imgs

# 3. 扫描 DTB magic (big-endian) - 前 500MB
print("\n扫描前 500MB 找 DTB magic (BE)...")
dtb_positions = []
with open(FW, 'rb') as f:
    data = f.read(500*1024*1024)
    for i in range(0, len(data)-8, 4):
        if data[i:i+4] == b'\xd0\x0d\xfe\xed':
            sz = struct.unpack_from('>I', data, i+4)[0]
            if sz > 0 and sz < len(data)-i and sz > 50:
            dtb_positions.append({'offset': i, 'offset_mb': round(i/1048576,1), 'size': sz, 'size_kb': round(sz/1024,1)})
            if len(dtb_positions) <= 10:
                print(f"  DTB(BE) at {i/1048576:.1f}MB size={sz/1024:.1f}KB")
            if len(dtb_positions) >= 20:
                break
result['dtb_positions'] = dtb_positions

# 4. 扫描 ext4 magic - 前 500MB
print("\n扫描前 500MB 找 ext4...")
ext4_count = 0
with open(FW, 'rb') as f:
    data = f.read(500*1024*1024)
    for i in range(0, len(data)-0x440, 4096):
        if struct.unpack_from('<H', data, i+0x438)[0] == 0xEF53:
            ext4_count += 1
            if ext4_count <= 13:
                print(f"  ext4 at {i/1048576:.1f}MB")
result['ext4_count_first_500MB'] = ext4_count

# 5. 扫描 CIF/gc5035/rkcif 字符串 - 前 500MB kernel 区域
print("\n扫描前 500MB 找 CIF/gc5035/rkcif 字符串...")
text = data.decode('latin-1', errors='replace')
for kw in ['rkcif', 'CIF', 'gc5035', 'rkisp', 'mipi_lvds', 'CONFIG_VIDEO_ROCKCHIP_CIF']:
    pos = text.find(kw)
    if pos >= 0:
        print(f"  '{kw}' at offset {pos/1048576:.1f}MB")
        result.setdefault('strings_found', []).append({'keyword': kw, 'offset': pos})
    else:
        print(f"  '{kw}' NOT FOUND in first 500MB")

# 6. 如果找到 boot.img，提取 DTB 并检查内容
if android_imgs:
    print("\n提取第一个 boot.img 的 DTB...")
    bi = android_imgs[0]
    boot_offset = bi['offset']
    boot_size = min(bi['total_size'], 100*1024*1024)  # 最多读 100MB
    with open(FW, 'rb') as f:
        f.seek(boot_offset)
        boot_data = f.read(boot_size)

    # 在 boot.img 内扫描 DTB (BE)
    for i in range(0, len(boot_data)-8, 4):
        if boot_data[i:i+4] == b'\xd0\x0d\xfe\xed':
            sz = struct.unpack_from('>I', boot_data, i+4)[0]
            if sz > 0 and sz < len(boot_data)-i and sz > 50:
                dtb_data = boot_data[i:i+sz]
                dtb_path = r"D:\Myfiles\RK3399\WorkBuddy_DTS\logs\20250913_boot_dtb.dtb"
                with open(dtb_path, 'wb') as out:
                    out.write(dtb_data)
                print(f"  DTB extracted: {dtb_path} ({sz} bytes)")

                # 检查 DTB 内容
                dtb_text = dtb_data.decode('latin-1', errors='replace')
                checks = {
                    'rk3399': 'rk3399' in dtb_text.lower(),
                    'edp': 'edp' in dtb_text.lower(),
                    'gc5035': 'gc5035' in dtb_text.lower(),
                    'gt9110': 'gt9110' in dtb_text.lower(),
                    'ak7755': 'ak7755' in dtb_text.lower(),
                    'ap6212': 'ap6212' in dtb_text.lower(),
                    'gmac': 'gmac' in dtb_text.lower(),
                    'compatible': 'compatible' in dtb_text,
                }
                print("  DTB content:")
                for k, v in checks.items():
                    print(f"    {k}: {'Y' if v else 'N'}")
                result['dtb_content'] = checks
                break
    else:
        print("  DTB not found in boot.img")

# 7. 保存 JSON
out_json = r"D:\Myfiles\RK3399\WorkBuddy_DTS\logs\20250913_evidence.json"
with open(out_json, 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print(f"\nJSON: {out_json}")

#!/usr/bin/env python3
"""
replace_dtb_rk.py - Rockchip 专用 DTB 替换工具
用途：在 boot.img 或固件中查找 DTB 偏移，替换为我们编译的 DTB
用法：
  python replace_dtb_rk.py <目标文件> <新DTB> [--output 输出文件]
  python replace_dtb_rk.py boot.img new.dtb --output boot_patched.img
  python replace_dtb_rk.py firmware.img new.dtb --output fw_patched.img
输出：替换后的文件 + 验证信息
"""
import os, sys, struct, argparse, shutil
from pathlib import Path

DTB_MAGIC = 0xd00dfeed

def find_dtb_offset(data):
    """在数据中查找 DTB 偏移"""
    for i in range(0, len(data) - 8, 4):
        val = struct.unpack_from('<I', data, i)[0]
        if val == DTB_MAGIC:
            sz = struct.unpack_from('<I', data, i+4)[0]
            if sz > 0 and sz < len(data) - i and sz > 100:
                return i, sz
    return None, None

def replace_dtb(target, new_dtb_path, output=None):
    """替换 DTB"""
    with open(target, 'rb') as f:
        data = bytearray(f.read())

    with open(new_dtb_path, 'rb') as f:
        new_dtb = f.read()

    # 查找原 DTB
    offset, orig_size = find_dtb_offset(data)
    if offset is None:
        print(f"❌ 未在 {target} 中找到 DTB")
        print(f"   可能原因：DTB 不在标准位置 / 非标准打包格式")
        print(f"   建议：用 imgRePacker 或 RKImageMaker 手动处理")
        return False

    print(f"✅ 找到原 DTB: offset=0x{offset:08x} ({offset/1048576:.1f}MB), size={orig_size} bytes")

    # 替换
    new_size = len(new_dtb)
    if new_size <= orig_size:
        # 直接替换，剩余填 0
        data[offset:offset+orig_size] = new_dtb + b'\x00' * (orig_size - new_size)
        print(f"✅ 替换成功（新DTB {new_size} bytes < 原 {orig_size} bytes）")
    else:
        # 新 DTB 更大，需要扩展
        print(f"⚠️  新 DTB ({new_size} bytes) > 原 DTB ({orig_size} bytes)")
        print(f"   需要用 RKImageMaker 重新打包 boot.img")
        return False

    # 写入输出
    out = output or target
    if out == target:
        backup = target + '.bak'
        shutil.copy2(target, backup)
        print(f"📦 原文件备份: {backup}")

    with open(out, 'wb') as f:
        f.write(data)

    # 验证
    with open(out, 'rb') as f:
        verify_data = f.read()
    v_offset, v_size = find_dtb_offset(verify_data)
    if v_offset is not None:
        with open(new_dtb_path, 'rb') as f:
            expected = f.read()
        if verify_data[v_offset:v_offset+len(expected)] == expected:
            print(f"✅ 验证通过: DTB 在 offset 0x{v_offset:08x}, 内容匹配")
        else:
            print(f"⚠️  DTB 位置正确但内容不匹配")
    else:
        print(f"❌ 验证失败: 输出文件中未找到 DTB")

    return True

def main():
    parser = argparse.ArgumentParser(description='Rockchip DTB 替换')
    parser.add_argument('target', help='目标文件 (boot.img 或固件)')
    parser.add_argument('dtb', help='新 DTB 文件')
    parser.add_argument('--output', '-o', help='输出文件 (默认覆盖原文件)')
    args = parser.parse_args()

    if not os.path.exists(args.target):
        print(f"❌ 文件不存在: {args.target}")
        return
    if not os.path.exists(args.dtb):
        print(f"❌ DTB 不存在: {args.dtb}")
        return

    print(f"目标: {args.target}")
    print(f"新 DTB: {args.dtb}")
    print(f"输出: {args.output or '覆盖原文件'}")
    print()

    replace_dtb(args.target, args.dtb, args.output)

if __name__ == '__main__':
    main()

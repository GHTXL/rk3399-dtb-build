#!/usr/bin/env python3
import struct, os

FW = r"D:\Myfiles\RK3399\IP12\FW\extracted\rk3399-elan-itp12-20250913.18_update.img"
OUT = r"D:\Myfiles\RK3399\WorkBuddy_DTS\20250913_extracted"
ARM64_MAGIC = b'\x41\x52\x4d\x64'

with open(FW, 'rb') as f:
    data = f.read(35*1024*1024)

pos = 0
found = False
while True:
    pos = data.find(ARM64_MAGIC, pos)
    if pos < 0:
        break
    for size_offset in [8, 12, 16, 20]:
        if pos + size_offset + 4 <= len(data):
            image_size = struct.unpack_from('<I', data, pos + size_offset)[0]
            if 1000000 < image_size < 30*1024*1024:
                for text_off in [4, 8, 0]:
                    if pos + text_off + 4 <= len(data):
                        text_offset = struct.unpack_from('<I', data, pos + text_off)[0]
                        if text_offset < 0x100000:
                            print(f"ARM64 at {pos/1048576:.2f}MB: size_offset={size_offset}, size={image_size/1048576:.1f}MB, text_offset=0x{text_offset:08x}")
                            img_data = data[pos:pos+image_size]
                            img_path = os.path.join(OUT, "Image")
                            with open(img_path, 'wb') as out:
                                out.write(img_data)
                            print(f"Image: {img_path} ({len(img_data)} bytes, {len(img_data)/1048576:.1f}MB)")
                            found = True
                            break
                if found:
                    break
    if found:
        break
    pos += 1

if not found:
    print("Not found, listing ARM64 magic positions:")
    pos = 0
    count = 0
    while count < 5:
        pos = data.find(ARM64_MAGIC, pos)
        if pos < 0:
            break
        print(f"  at {pos/1048576:.2f}MB: {data[pos:pos+16].hex()}")
        pos += 1
        count += 1

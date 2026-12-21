#!/usr/bin/env python3
"""简单串口读取 - 重启后持续读取"""
import serial, time, sys

PORT = 'COM5'
BAUD = 1500000

try:
    ser = serial.Serial(PORT, BAUD, timeout=1)
    print(f"✅ 串口已打开")
except Exception as e:
    print(f"❌ {e}")
    sys.exit(1)

# 发送 reboot
ser.write(b'reboot\n')
print("重启已发送，等待 U-Boot...")

# 持续读取 30 秒
start = time.time()
all_output = ''
while time.time() - start < 30:
    chunk = ser.read(ser.in_waiting or 1)
    if chunk:
        text = chunk.decode('latin-1', errors='replace')
        all_output += text
        # 实时输出
        sys.stdout.write(text)
        sys.stdout.flush()
        
        # 检测到 U-Boot 提示时发送 Ctrl-C
        if 'Hit me' in text or 'Hit any key' in text or 'U-Boot' in text:
            print("\n\n=== 检测到 U-Boot，发送 Ctrl-C ===")
            ser.write(b'\x03')
            time.sleep(2)
            # 读取 U-Boot prompt
            more = ser.read(ser.in_waiting or 4096).decode('latin-1', errors='replace')
            print(more)
            all_output += more
            
            # 执行 printenv
            time.sleep(1)
            for cmd in ['printenv bootcmd', 'printenv bootargs', 'printenv kernel_addr_r', 'printenv fdt_addr_r']:
                ser.write((cmd + '\n').encode())
                time.sleep(2)
                resp = ser.read(ser.in_waiting or 4096).decode('latin-1', errors='replace')
                print(f"\n>>> {cmd}\n{resp}")
                all_output += resp
            
            break

ser.close()
print("\n\n串口已关闭")
print(f"\n总输出长度: {len(all_output)} 字符")

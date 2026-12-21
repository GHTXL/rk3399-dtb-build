#!/usr/bin/env python3
"""重启板子，捕获 U-Boot prompt，执行 printenv"""
import serial, time, sys

PORT = 'COM5'
BAUD = 1500000

try:
    ser = serial.Serial(PORT, BAUD, timeout=1)
    print("✅ 串口已打开")
except Exception as e:
    print(f"❌ {e}")
    sys.exit(1)

# 发送 reboot
print("发送 reboot...")
ser.write(b'reboot\n')
time.sleep(1)

# 持续读取输出，捕获 U-Boot prompt
print("等待 U-Boot 启动...")
all_output = ''
uboot_found = False

start = time.time()
while time.time() - start < 45:
    chunk = ser.read(ser.in_waiting or 1)
    if chunk:
        text = chunk.decode('latin-1', errors='replace')
        all_output += text
        sys.stdout.write(text)
        sys.stdout.flush()
        
        # 检测 U-Boot 提示
        if 'Hit me' in text or 'Hit any key' in text or 'U-Boot' in text:
            print("\n\n=== 检测到 U-Boot 提示，发送 Ctrl-C ===")
            time.sleep(0.5)
            ser.write(b'\x03')
            time.sleep(2)
            
            # 读取 U-Boot prompt
            more = ser.read(ser.in_waiting or 4096).decode('latin-1', errors='replace')
            all_output += more
            print(more)
            
            if '=>' in more or 'U-Boot' in more:
                uboot_found = True
                print("\n✅ U-Boot prompt 已获取！")
                
                # 执行 printenv
                time.sleep(1)
                for cmd in ['printenv bootcmd', 'printenv bootargs', 'printenv kernel_addr_r', 'printenv fdt_addr_r', 'printenv bootdelay']:
                    ser.write((cmd + '\n').encode())
                    time.sleep(2)
                    resp = ser.read(ser.in_waiting or 4096).decode('latin-1', errors='replace')
                    print(f"\n>>> {cmd}\n{resp}")
                    all_output += resp
                
                break
    else:
        time.sleep(0.3)

if not uboot_found:
    print(f"\n\n❌ 未检测到 U-Boot prompt")
    print(f"输出末尾: {all_output[-300:]}")

ser.close()
print("\n串口已关闭")

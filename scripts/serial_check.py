#!/usr/bin/env python3
"""检查板子是否响应"""
import serial, time

PORT = 'COM5'
BAUD = 1500000

try:
    ser = serial.Serial(PORT, BAUD, timeout=2)
    print(f"串口已打开")
except Exception as e:
    print(f"打开失败: {e}")
    exit(1)

# 发送回车唤醒
print("发送回车...")
ser.write(b'\n')
time.sleep(2)
resp = ser.read(ser.in_waiting or 4096).decode('latin-1', errors='replace')
print(f"响应: {repr(resp[:200])}")

# 发送 echo 测试
print("\n发送 echo test...")
ser.write(b'echo hello_from_board\n')
time.sleep(2)
resp = ser.read(ser.in_waiting or 4096).decode('latin-1', errors='replace')
print(f"响应: {repr(resp[:200])}")

if 'hello_from_board' in resp:
    print("\n✅ 板子响应正常！")
    
    # 执行 printenv（如果在 Debian 里，这不是 U-Boot）
    print("\n当前在 Debian 里，printenv 不可用")
    print("需要重启进 U-Boot 才能 printenv")
    
    # 检查当前是否已在 U-Boot
    ser.write(b'printenv bootcmd\n')
    time.sleep(2)
    resp = ser.read(ser.in_waiting or 4096).decode('latin-1', errors='replace')
    print(f"printenv bootcmd: {repr(resp[:200])}")
    
    if 'bootcmd' in resp and '=' in resp:
        print("✅ 在 U-Boot 中！")
    elif 'not defined' in resp or 'error' in resp:
        print("在 Debian 中（printenv 不是 U-Boot 命令）")
else:
    print("\n❌ 板子无响应")

ser.close()

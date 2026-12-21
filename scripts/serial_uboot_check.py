#!/usr/bin/env python3
"""串口 U-Boot 环境检查 - 重启板子进 U-Boot"""
import serial, time, sys

PORT = 'COM5'
BAUD = 1500000

def send_and_read(ser, cmd, wait=3):
    print(f"\n>>> {cmd}")
    ser.write((cmd + '\n').encode())
    time.sleep(wait)
    response = ''
    for _ in range(20):
        chunk = ser.read(ser.in_waiting or 1)
        if chunk:
            response += chunk.decode('latin-1', errors='replace')
        else:
            time.sleep(0.5)
            chunk = ser.read(ser.in_waiting or 1)
            if chunk:
                response += chunk.decode('latin-1', errors='replace')
            else:
                break
    print(response)
    return response

def main():
    try:
        ser = serial.Serial(PORT, BAUD, timeout=2)
        print(f"✅ 串口已打开: {PORT} @ {BAUD}")
    except Exception as e:
        print(f"❌ 打开失败: {e}")
        return

    try:
        # 发送 reboot loader 进入 U-Boot
        print("\n=== 发送 reboot loader ===")
        ser.write(b'sudo reboot loader\n')
        time.sleep(5)
        
        # 读取重启输出
        response = ''
        for _ in range(30):
            chunk = ser.read(ser.in_waiting or 1)
            if chunk:
                response += chunk.decode('latin-1', errors='replace')
            else:
                time.sleep(0.5)
                chunk = ser.read(ser.in_waiting or 1)
                if chunk:
                    response += chunk.decode('latin-1', errors='replace')
                else:
                    break
        
        print(response[:500] if response else "(no response)")
        
        # 发送中断键进 U-Boot
        print("\n=== 尝试中断进 U-Boot ===")
        for _ in range(5):
            ser.write(b'\x03')  # Ctrl-C
            time.sleep(0.5)
        
        time.sleep(2)
        response = ser.read(ser.in_waiting or 1).decode('latin-1', errors='replace')
        print(response if response else "(no U-Boot prompt)")
        
        # 如果看到 U-Boot prompt，执行 printenv
        if 'U-Boot' in response or '=>' in response or 'Hit me' in response:
            print("\n=== U-Boot prompt detected! ===")
            send_and_read(ser, 'printenv bootcmd', wait=2)
            send_and_read(ser, 'printenv bootargs', wait=2)
            send_and_read(ser, 'printenv kernel_addr_r', wait=2)
            send_and_read(ser, 'printenv fdt_addr_r', wait=2)
            send_and_read(ser, 'printenv', wait=5)
        else:
            print("\n未检测到 U-Boot prompt，可能需要手动重启板子")
            print("请手动重启板子，启动时按 Ctrl-C 中断")
            
    finally:
        ser.close()
        print("\n串口已关闭")

if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""串口通信脚本 - COM5 1500000 8N1"""
import serial, serial.tools.list_ports, time, sys, threading

PORT = 'COM5'
BAUD = 1500000
TIMEOUT = 2

def open_serial():
    try:
        ser = serial.Serial(PORT, BAUD, timeout=TIMEOUT)
        print(f"✅ 串口已打开: {PORT} @ {BAUD}")
        return ser
    except Exception as e:
        print(f"❌ 打开串口失败: {e}")
        return None

def send_cmd(ser, cmd, wait=3):
    """发送命令并读取响应"""
    print(f"\n>>> {cmd}")
    ser.write((cmd + '\n').encode())
    time.sleep(wait)
    response = ''
    while True:
        chunk = ser.read(ser.in_waiting or 1)
        if chunk:
            response += chunk.decode('latin-1', errors='replace')
        else:
            break
    print(response)
    return response

def main():
    # 列出可用串口
    print("可用串口:")
    for p in serial.tools.list_ports.comports():
        print(f"  {p.device}: {p.description}")
    
    ser = open_serial()
    if not ser:
        return
    
    try:
        # 唤醒 U-Boot（发送任意键）
        print("\n=== 唤醒 U-Boot ===")
        ser.write(b'\n')
        time.sleep(1)
        resp = ser.read(ser.in_waiting or 1).decode('latin-1', errors='replace')
        print(resp if resp else "(no response)")
        
        # printenv 关键变量
        print("\n=== printenv kernel_addr_r ===")
        send_cmd(ser, 'printenv kernel_addr_r', wait=2)
        
        print("\n=== printenv fdt_addr_r ===")
        send_cmd(ser, 'printenv fdt_addr_r', wait=2)
        
        print("\n=== printenv bootargs ===")
        send_cmd(ser, 'printenv bootargs', wait=2)
        
        print("\n=== printenv bootcmd ===")
        send_cmd(ser, 'printenv bootcmd', wait=2)
        
        print("\n=== printenv === (全部环境变量)")
        send_cmd(ser, 'printenv', wait=3)
        
    finally:
        ser.close()
        print("\n串口已关闭")

if __name__ == '__main__':
    main()

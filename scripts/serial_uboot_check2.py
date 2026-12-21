#!/usr/bin/env python3
"""串口 U-Boot 环境检查 - 正常重启中断进 U-Boot"""
import serial, time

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
        # 正常重启
        print("\n=== 正常重启 ===")
        ser.write(b'reboot\n')
        time.sleep(3)
        
        # 持续读取输出，等待 U-Boot 启动
        print("\n=== 等待 U-Boot 启动 ===")
        response = ''
        for _ in range(120):  # 最多等 60 秒
            chunk = ser.read(ser.in_waiting or 1)
            if chunk:
                response += chunk.decode('latin-1', errors='replace')
                # 检查是否出现 U-Boot 提示
                if 'U-Boot' in response or 'Hit me' in response or 'Hit any key' in response:
                    print(f"\n✅ U-Boot prompt detected!")
                    # 发送 Ctrl-C 中断
                    ser.write(b'\x03')
                    time.sleep(1)
                    # 读取 U-Boot prompt
                    more = ser.read(ser.in_waiting or 1).decode('latin-1', errors='replace')
                    response += more
                    print(more if more else "(waiting for prompt)")
                    
                    # 执行 printenv
                    time.sleep(1)
                    send_and_read(ser, 'printenv bootcmd', wait=2)
                    send_and_read(ser, 'printenv bootargs', wait=2)
                    send_and_read(ser, 'printenv kernel_addr_r', wait=2)
                    send_and_read(ser, 'printenv fdt_addr_r', wait=2)
                    send_and_read(ser, 'printenv bootdelay', wait=2)
                    break
            else:
                time.sleep(0.5)
        
        if 'U-Boot' not in response and 'Hit me' not in response:
            print(f"\n未检测到 U-Boot prompt")
            print(f"Response so far: {response[-500:]}")
    finally:
        ser.close()
        print("\n串口已关闭")

if __name__ == '__main__':
    main()

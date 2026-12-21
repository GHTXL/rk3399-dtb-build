#!/usr/bin/env python3
"""串口体检 - 在 Debian 里执行只读命令"""
import serial, time, sys

PORT = 'COM5'
BAUD = 1500000

def send_and_read(ser, cmd, wait=3):
    """发送命令并读取响应"""
    print(f"\n{'='*60}")
    print(f">>> {cmd}")
    print(f"{'='*60}")
    ser.write((cmd + '\n').encode())
    time.sleep(wait)
    response = ''
    # 持续读取直到有提示符
    for _ in range(10):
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
        # 唤醒
        ser.write(b'\n')
        time.sleep(1)
        ser.read(ser.in_waiting or 1)
        
        # 体检命令
        send_and_read(ser, 'echo "===== 1. uname -a ====="')
        send_and_read(ser, 'uname -a', wait=2)
        
        send_and_read(ser, 'echo "===== 2. cmdline ====="')
        send_and_read(ser, 'cat /proc/cmdline', wait=2)
        
        send_and_read(ser, 'echo "===== 3. lsblk ====="')
        send_and_read(ser, 'lsblk', wait=3)
        
        send_and_read(ser, 'echo "===== 4. readlink boot ====="')
        send_and_read(ser, 'readlink -f /dev/disk/by-partlabel/boot', wait=2)
        
        send_and_read(ser, 'echo "===== 5. readlink rootfs ====="')
        send_and_read(ser, 'readlink -f /dev/disk/by-partlabel/rootfs', wait=2)
        
        send_and_read(ser, 'echo "===== 6. readlink uboot ====="')
        send_and_read(ser, 'readlink -f /dev/disk/by-partlabel/uboot', wait=2)
        
        send_and_read(ser, 'echo "===== 7. config.gz CIF ====="')
        send_and_read(ser, 'zcat /proc/config.gz 2>/dev/null | grep -E "ROCKCHIP_CIF|ROCKCHIP_ISP" || echo "no config.gz"', wait=3)
        
        send_and_read(ser, 'echo "===== 8. /boot/config CIF ====="')
        send_and_read(ser, 'cat /boot/config-$(uname -r) 2>/dev/null | grep -E "ROCKCHIP_CIF|ROCKCHIP_ISP" || echo "no /boot/config"', wait=3)
        
        send_and_read(ser, 'echo "===== 9. modules dir ====="')
        send_and_read(ser, 'ls /lib/modules/$(uname -r) 2>/dev/null | head -20 || echo "no modules dir"', wait=3)
        
        send_and_read(ser, 'echo "===== 10. lsmod cif/isp ====="')
        send_and_read(ser, 'lsmod | grep -Ei "cif|isp|gc5035" || echo "no cif/isp modules"', wait=3)
        
        send_and_read(ser, 'echo "===== 11. DTB gc5035 ====="')
        send_and_read(ser, 'grep -R "gc5035" /proc/device-tree 2>/dev/null || echo "gc5035 NOT in DTB"', wait=3)
        
        send_and_read(ser, 'echo "===== 12. DTB gt9110 ====="')
        send_and_read(ser, 'grep -R "gt9110" /proc/device-tree 2>/dev/null || echo "gt9110 NOT in DTB"', wait=3)
        
        send_and_read(ser, 'echo "===== 13. DTB ak7755 ====="')
        send_and_read(ser, 'grep -R "ak7755" /proc/device-tree 2>/dev/null || echo "ak7755 NOT in DTB"', wait=3)
        
        send_and_read(ser, 'echo "===== 14. video devices ====="')
        send_and_read(ser, 'ls -la /dev/video* 2>/dev/null || echo "no video devices"', wait=2)
        
        send_and_read(ser, 'echo "===== 15. dmesg gc5035/rkcif/rkisp ====="')
        send_and_read(ser, 'dmesg | grep -i "gc5035\\|rkcif\\|rkisp\\|iq" | tail -30', wait=3)
        
        send_and_read(ser, 'echo "===== 16. IQ files ====="')
        send_and_read(ser, 'find /etc/iqfiles /etc/camera /vendor/etc/camera -name "*gc5035*" 2>/dev/null; ls -la /etc/iqfiles/ 2>/dev/null | head -20', wait=3)
        
        send_and_read(ser, 'echo "===== 17. rootfs dev ====="')
        send_and_read(ser, 'readlink -f /dev/disk/by-partlabel/rootfs; readlink -f /dev/disk/by-partlabel/boot; readlink -f /dev/disk/by-partlabel/uboot', wait=2)
        
        send_and_read(ser, 'echo "===== 体检完成 ====="')
        
    finally:
        ser.close()
        print("\n串口已关闭")

if __name__ == '__main__':
    main()

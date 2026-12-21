#!/usr/bin/env python3
"""串口操作 - 确认 U-Boot bootcmd + 备份 boot 分区"""
import serial, time

PORT = 'COM5'
BAUD = 1500000

def send_and_read(ser, cmd, wait=3):
    print(f"\n>>> {cmd}")
    ser.write((cmd + '\n').encode())
    time.sleep(wait)
    response = ''
    for _ in range(15):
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

        # ===== 1. 备份 boot 分区 =====
        send_and_read(ser, 'echo "===== 备份 boot ====="', wait=1)
        send_and_read(ser, 'dd if=/dev/mmcblk2p4 of=/userdata/boot_backup_good_$(date +%Y%m%d%H%M).img bs=1M', wait=10)

        # ===== 2. 备份其他关键分区 =====
        send_and_read(ser, 'mkdir -p /userdata/backup_$(date +%Y%m%d%H%M)', wait=2)
        send_and_read(ser, 'dd if=/dev/mmcblk2p1 of=/userdata/backup_uboot.img bs=1M', wait=5)
        send_and_read(ser, 'dd if=/dev/mmcblk2p2 of=/userdata/backup_trust.img bs=1M', wait=5)
        send_and_read(ser, 'dd if=/dev/mmcblk2p3 of=/userdata/backup_misc.img bs=1M', wait=2)
        send_and_read(ser, 'sgdisk --backup=/userdata/backup_gpt.bin /dev/mmcblk2 2>/dev/null || echo "sgdisk failed"', wait=3)

        # ===== 3. 确认备份 =====
        send_and_read(ser, 'ls -lh /userdata/boot_backup_good_*.img', wait=3)
        send_and_read(ser, 'ls -lh /userdata/backup_*.img /userdata/backup_gpt.bin 2>/dev/null', wait=3)

        # ===== 4. 确认 U-Boot bootcmd（需要重启进 U-Boot 才能看到）=====
        send_and_read(ser, 'echo "===== 当前 bootcmd 需要从 U-Boot 查看 ====="', wait=1)
        send_and_read(ser, 'echo "重启时中断进 U-Boot 后执行 printenv bootcmd"', wait=1)

        # ===== 5. 准备 boot_test 目录 =====
        send_and_read(ser, 'mkdir -p /userdata/boot_test/boot', wait=1)
        send_and_read(ser, 'mkdir -p /userdata/boot_test/etc/iqfiles', wait=1)
        send_and_read(ser, 'echo "boot_test 目录已创建"', wait=1)

    finally:
        ser.close()
        print("\n串口已关闭")

if __name__ == '__main__':
    main()

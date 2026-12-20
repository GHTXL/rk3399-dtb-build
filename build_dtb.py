#!/usr/bin/env python3
"""
RK3399 DTB 编译与验证脚本
================================
功能：
  1. 本地有 dtc → 本地编译
  2. 本地无 dtc → 调用 GitHub Actions 编译
  3. 验证 DTB 内容（检查关键节点）
  4. 对比完整版和精简版 DTB

用法：
  python build_dtb.py                    # 编译全部
  python build_dtb.py --full             # 只编译完整版
  python build_dtb.py --minimal           # 只编译精简版
  python build_dtb.py --verify            # 只验证已有 DTB
  python build_dtb.py --clean             # 清理临时文件
"""

import os
import sys
import subprocess
import struct
import argparse
import json
import urllib.request
from pathlib import Path

# ============ 配置 ============
WORK_DIR = Path(r"D:\Myfiles\RK3399\WorkBuddy_DTS")
KERNEL_SRC = Path(r"D:\Myfiles\RK3399\IP12\DTS\kernel")
TOOLS_DIR = WORK_DIR / ".tools"
DTS_DIR = WORK_DIR

FULL_DTS = "rk3399-elan-itp-linux.dts"
MINIMAL_DTS = "DIY_RK3399_1920_1080.dts"

FULL_DTB = WORK_DIR / "rk3399-elan-itp-linux.dtb"
MINIMAL_DTB = WORK_DIR / "DIY_RK3399_1920_1080.dtb"

GITHUB_REPO = "GHTXL/rk3399-dtb-build"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")


def find_dtc():
    """查找 dtc 可执行文件"""
    result = subprocess.run(["where", "dtc"], capture_output=True)
    if result.returncode == 0:
        return result.stdout.strip().split("\n")[0]
    dtc_path = TOOLS_DIR / "dtc.exe"
    if dtc_path.exists():
        return str(dtc_path)
    return None


def compile_local(dts_file, dtb_file):
    """本地编译 DTS → DTB"""
    print(f"\n🔧 本地编译: {dts_file.name}")

    cpp = "cpp"
    dtc = find_dtc()
    if not dtc:
        print("  ❌ 本地无 dtc")
        return False

    include_dirs = [
        DTS_DIR,
        KERNEL_SRC / "include",
        KERNEL_SRC / "arch/arm64/boot/dts/rockchip",
    ]

    # 预处理
    preprocessed = WORK_DIR / f".{dts_file.stem}.pp.dts"
    inc1 = str(DTS_DIR)
    inc2 = str(KERNEL_SRC / "include")
    inc3 = str(KERNEL_SRC / "arch/arm64/boot/dts/rockchip")
    cmd = 'cpp -nostdinc -I "{}" -I "{}" -I "{}" -undef -x assembler-with-cpp "{}" > "{}" 2>/dev/null'.format(
        inc1, inc2, inc3, dts_file, preprocessed
    )
    subprocess.run(cmd, shell=True)

    if not preprocessed.exists():
        print("  ❌ cpp 预处理失败")
        return False

    # 编译 DTB
    cmd = f'"{dtc}" -I dts -O dtb -o "{dtb_file}" "{preprocessed}"'
    result = subprocess.run(cmd, shell=True, capture_output=True)

    preprocessed.unlink(missing_ok=True)

    if result.returncode != 0:
        print(f"  ❌ dtc 失败: {result.stderr[:300]}")
        return False

    print(f"  ✅ 编译成功: {dtb_file.stat().st_size} bytes")
    return True


def compile_github(dts_name, dtb_name):
    """调用 GitHub Actions 编译"""
    print(f"\n🌐 GitHub Actions 编译: {dts_name}")

    # 推送代码触发 workflow
    # (代码已在仓库中，只需触发 workflow)
    headers = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

    # 触发 workflow
    url = f"https://api.github.com/repos/{GITHUB_REPO}/actions/workflows/build-full-dtb.yml/dispatches"
    data = json.dumps({"ref": "main"}).encode()
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(f"  ✅ Workflow 已触发")
    except Exception as e:
        print(f"  ⚠️  触发失败: {e}")
        print(f"  请手动打开: https://github.com/{GITHUB_REPO}/actions")
        print(f"  → Run workflow → build-full-dtb.yml")
        return False

    # 等待编译完成
    print(f"  ⏳ 等待编译...")
    import time
    for i in range(12):  # 最多等 6 分钟
        time.sleep(30)
        try:
            runs_url = f"https://api.github.com/repos/{GITHUB_REPO}/actions/runs?per_page=1&branch=main"
            with urllib.request.urlopen(runs_url, timeout=10) as resp:
                runs = json.loads(resp.read())
                if runs.get("workflow_runs"):
                    run = runs["workflow_runs"][0]
                    if run["status"] == "completed":
                        if run["conclusion"] == "success":
                            print(f"  ✅ 编译成功!")
                            # 下载 artifact
                            artifacts_url = f"https://api.github.com/repos/{GITHUB_REPO}/actions/runs/{run['id']}/artifacts"
                            with urllib.request.urlopen(artifacts_url, timeout=10) as resp:
                                artifacts = json.loads(resp.read())
                                for art in artifacts.get("artifacts", []):
                                    if art["name"] == "dtb-full":
                                        print(f"  📥 下载 DTB ({art['size_in_bytes']} bytes)...")
                                        dl_url = f"https://github.com/{GITHUB_REPO}/actions/runs/{run['id']}/artifacts/{art['id']}"
                                        urllib.request.urlretrieve(dl_url, dtb_name)
                                        print(f"  ✅ 已保存: {dtb_name}")
                                        return True
                        else:
                            print(f"  ❌ 编译失败: {run['conclusion']}")
                            return False
        except:
            pass
        print(f"  ... 等待中 ({(i+1)*30}s)")

    print(f"  ⏰ 超时")
    return False


def compile_dtb(dts_file, dtb_file):
    """编译 DTS → DTB（自动选择本地或 GitHub）"""
    # 先尝试本地
    if find_dtc():
        return compile_local(dts_file, dtb_file)
    else:
        # 用 GitHub Actions
        return compile_github(dts_file.name, str(dtb_file))


def verify_dtb(dtb_file):
    """验证 DTB 文件内容"""
    print(f"\n🔍 验证: {dtb_file.name}")

    if not dtb_file.exists():
        print(f"  ❌ 文件不存在: {dtb_file}")
        return False

    with open(dtb_file, "rb") as f:
        data = f.read()

    # 检查 DTB magic
    magic = struct.unpack_from("<I", data, 0)[0]
    if magic != 0xd00dfeed:
        print(f"  ❌ DTB magic 不匹配: 0x{magic:08x}")
        return False
    print(f"  ✅ DTB magic: 0xd00dfeed")

    dtb_size = struct.unpack_from("<I", data, 4)[0]
    print(f"  ✅ DTB 大小: {dtb_size} bytes ({dtb_size/1024:.1f} KB)")

    # 检查关键节点
    text = data.decode("latin-1")

    checks = {
        "camera (gc5035)": "gc5035" in text,
        "display (edp)": "edp" in text.lower(),
        "touch (gt9110)": "gt9110" in text.lower(),
        "wifi (ap6212)": "ap6212" in text.lower(),
        "audio (ak7755)": "ak7755" in text.lower(),
        "network (gmac)": "gmac" in text.lower(),
        "eMMC": "emmc" in text.lower() or "mmc" in text.lower(),
        "USB": "usb" in text.lower(),
        "HDMI": "hdmi" in text.lower(),
        "backlight": "backlight" in text.lower(),
        "PWM": "pwm" in text.lower(),
        "I2C": "i2c" in text.lower(),
        "UART": "uart" in text.lower(),
        "GPIO": "gpio" in text.lower(),
    }

    passed = 0
    total = len(checks)
    for name, found in checks.items():
        status = "✅" if found else "⚠️"
        print(f"  {status} {name}")
        if found:
            passed += 1

    print(f"\n  📊 结果: {passed}/{total} 节点通过")
    return passed >= total * 0.8


def compare_dtb():
    """对比两个 DTB"""
    print(f"\n📊 DTB 对比:")
    if FULL_DTB.exists():
        print(f"  完整版:   {FULL_DTB.stat().st_size} bytes ({FULL_DTB.stat().st_size/1024:.1f} KB)")
    else:
        print(f"  完整版:   未编译")
    if MINIMAL_DTB.exists():
        print(f"  精简版: {MINIMAL_DTB.stat().st_size} bytes ({MINIMAL_DTB.stat().st_size/1024:.1f} KB)")
    else:
        print(f"  精简版: 未编译")

    if FULL_DTB.exists() and MINIMAL_DTB.exists():
        diff = abs(FULL_DTB.stat().st_size - MINIMAL_DTB.stat().st_size)
        print(f"  差异: {diff} bytes")


def clean():
    """清理临时文件"""
    print("\n🧹 清理临时文件...")
    for f in WORK_DIR.glob(".*.pp.dts*"):
        f.unlink()
        print(f"  删除: {f.name}")
    print("  ✅ 清理完成")


def main():
    parser = argparse.ArgumentParser(description="RK3399 DTB 编译与验证")
    parser.add_argument("--full", action="store_true", help="只编译完整版")
    parser.add_argument("--minimal", action="store_true", help="只编译精简版")
    parser.add_argument("--verify", action="store_true", help="只验证已有 DTB")
    parser.add_argument("--clean", action="store_true", help="清理临时文件")
    args = parser.parse_args()

    print("=" * 60)
    print("RK3399 DTB 编译与验证")
    print("=" * 60)

    # 检查 dtc
    print("\n🔧 检查编译工具:")
    dtc = find_dtc()
    if dtc:
        print(f"  ✅ dtc: {dtc}")
        print(f"  📍 使用本地编译")
    else:
        print(f"  ❌ dtc: 未安装")
        print(f"  📍 将使用 GitHub Actions 编译")

    if args.clean:
        clean()
        return

    if args.verify:
        if FULL_DTB.exists():
            verify_dtb(FULL_DTB)
        if MINIMAL_DTB.exists():
            verify_dtb(MINIMAL_DTB)
        compare_dtb()
        return

    if args.full:
        compile_dtb(DTS_DIR / FULL_DTS, FULL_DTB)
        verify_dtb(FULL_DTB)
    elif args.minimal:
        compile_dtb(DTS_DIR / MINIMAL_DTS, MINIMAL_DTB)
        verify_dtb(MINIMAL_DTB)
    else:
        compile_dtb(DTS_DIR / FULL_DTS, FULL_DTB)
        verify_dtb(FULL_DTB)
        compile_dtb(DTS_DIR / MINIMAL_DTS, MINIMAL_DTB)
        verify_dtb(MINIMAL_DTB)
        compare_dtb()

    print("\n" + "=" * 60)
    print("✅ 完成")
    print("=" * 60)
    print(f"\n输出文件:")
    if FULL_DTB.exists():
        print(f"  完整版: {FULL_DTB}")
    if MINIMAL_DTB.exists():
        print(f"  精简版: {MINIMAL_DTB}")


if __name__ == "__main__":
    main()

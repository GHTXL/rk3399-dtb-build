# GitHub Actions 授权计划

> 授权时间：2026-12-21
> 授权人：GHTXL
> 约束：只操作 GHTXL/rk3399-dtb-build，不创建/删除仓库，不 force push，不泄露 Secrets

---

## 一、当前仓库列表与用途

| 仓库 | 用途 | 状态 |
|------|------|------|
| GHTXL/rk3399-dtb-build | DTB 编译 + 固件解析脚本 + 适配方案 | ✅ 活跃 |
| GHTXL/amlogic-s9xxx-openwrt | OpenWrt 编译（已有，不操作） | 🔒 只读 |
| GHTXL/x-wrt-build-release | XWrt/Kwrt 编译（已有，不操作） | 🔒 只读 |
| GHTXL/Padavan-Build | Padavan 固件（已有，不操作） | 🔒 只读 |

---

## 二、现有 Workflow 清单

### 1. Build DTB（ci.yml）

| 项目 | 内容 |
|------|------|
| 触发条件 | push 到 main 分支 |
| 内核版本 | develop-4.4（固定） |
| DTS 文件 | DIY_RK3399_1920_1080.dts（精简版） |
| 工具链 | device-tree-compiler + gcc + cpp（apt 固定版本） |
| 输出 Artifact | dtb-4.4（DIY_RK3399_1920_1080.dtb, ~16.9KB） |
| 超时 | 无（待补 timeout-minutes） |
| 当前状态 | ✅ 成功 |

### 2. Build Full DTB（build-full-dtb.yml）

| 项目 | 内容 |
|------|------|
| 触发条件 | push 到 main 分支 |
| 内核版本 | develop-4.4 + 厂商版 rk3399.dtsi（固定） |
| DTS 文件 | rk3399-elan-itp-linux.dts（完整版）+ 7 个 .dtsi |
| 工具链 | device-tree-compiler + gcc + cpp |
| 输出 Artifact | dtb-full（rk3399-elan-itp-linux.dtb, ~18.5KB） |
| 超时 | 无（待补 timeout-minutes） |
| 当前状态 | ✅ 成功 |

---

## 三、本次授权范围内的改动计划（只列计划，不执行）

### 计划 1：补 timeout-minutes（安全约束）

```
修改：ci.yml + build-full-dtb.yml
改动：添加 timeout-minutes: 10
原因：防止 workflow 卡死消耗额度
风险：无
```

### 计划 2：补 RKF 解包脚本（GitHub Actions）

```
新增：scripts/unpack_rkf.py
用途：解包 RKF update.img → 提取 boot.img / dtb / 各分区
触发：手动 workflow（workflow_dispatch）
输出：解包后的分区文件列表
风险：无（只读解析，不修改固件）
```

### 计划 3：补全文件 DTB 扫描脚本

```
新增：scripts/verify_rkf.py
用途：分块扫描 RKF 整包内 DTB 偏移（全文件，不限 500MB）
触发：手动 workflow
输出：DTB 偏移位置 + 大小
风险：无
```

### 计划 4：多内核版本 DTB 编译（待 Android 10 验证成功后）

```
新增：workflows/build-dtb-4.19.yml（develop-4.19）
新增：workflows/build-dtb-5.10.yml（develop-5.10）
触发：push 或手动
输出：dtb-4.19, dtb-5.10
前提：Android 10 DTB 替换验证成功
```

### 计划 5：打 Tag（构建成功后）

```
tag: dtb-4.4-v1（首次成功构建后）
tag: dtb-full-v1（完整版成功构建后）
```

---

## 四、需要人工确认的步骤

| # | 步骤 | 原因 | 确认方式 |
|---|------|------|---------|
| 1 | 推送计划 1-3 的代码到 GitHub | 修改 workflow 文件 | 人工确认后 push |
| 2 | 触发 RKF 解包 workflow | 需要 GitHub Actions 额度 | 人工点击 Run workflow |
| 3 | Android 10 DTB 替换后刷入设备 | 刷机操作 | 人工用 RKDevTool 执行 |
| 4 | Android 13 / Linux DTB 替换后刷入 | 刷机操作 | 人工确认 |
| 5 | FriendlyWrt 跨系统刷机 | 高风险，重写分区表 | 人工确认 + 备份 |
| 6 | 打 Tag | 发布标记 | 人工确认 |

---

## 五、安全约束确认

```
✅ 只操作 GHTXL/rk3399-dtb-build
✅ 不创建/删除/转移仓库
✅ 不修改仓库可见性
✅ 不读取/打印 Secrets/Token/SSH Key/PAT
✅ 不 force push / 不删除分支 / 不重写历史
✅ 不修改 main/master 保护规则
✅ 不关闭 Actions 安全策略
✅ Artifacts 只保留在 GitHub 仓库内
✅ workflow 固定内核版本/DTS/工具链版本
✅ 构建前 dtc 语法检查，失败即停止
✅ 不自动重试掩盖错误
✅ 日志不打印环境变量全量内容
✅ 每个 workflow 设 timeout-minutes
✅ 构建失败只输出关键错误行
✅ 每个内核版本独立 workflow
✅ DTS 改动单独 commit，message 写清节点/原因/硬件
✅ 构建成功打 tag，Artifact 带版本号
✅ 不自动写入 Release / 不自动替换固件
✅ 不自动刷机 / 不自动下载固件 / 不自动修改 partition
✅ 不自动覆盖备份文件
✅ 不删除仓库文件 / 不清空分支 / 不关闭 workflow
✅ 所有删除/覆盖/刷写/发布操作先输出计划等确认
```

---

## 六、本地与云端分工

```
云端（GitHub Actions）：
  ✅ 编译 DTB（dtc + cpp）
  ✅ 编译内核 Image（远期）
  ✅ 打包 Artifact（dtb 文件）
  ✅ 解析 RKF 结构（脚本）

本地（Windows）：
  ✅ 下载 Artifact
  ✅ 替换固件 dtb（replace_dtb_rk.py）
  ✅ 校验镜像（verify_img.py）
  ✅ 刷机（RKDevTool，人工执行）
  ✅ 备份（dd 命令，人工执行）
```

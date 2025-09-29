# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 項目概述

基於 Python 3.12 的 LiDAR 控制與可視化系統，支援實時 3D 點雲顯示、數據保存與分析。系統提供 matplotlib 和 PyVista 雙引擎渲染，支援 UDP 通訊控制 LiDAR 設備。核心功能包括 fire 指令控制、點雲數據處理與 3D 視覺化。

## 核心開發指令

### 使用虛擬環境
```bash
# Windows 環境下啟動虛擬環境
venv\Scripts\activate.bat               # CMD 使用
.\venv\Scripts\activate.ps1             # PowerShell 使用
source venv/Scripts/activate            # Git Bash 使用

# 或直接使用虛擬環境的 Python（推薦）
venv/Scripts/python.exe main.py         # Git Bash/MinGW 環境
venv\Scripts\python.exe main.py         # Windows CMD 環境
```

### 運行主程式
```bash
# 主系統 GUI（支援 matplotlib/PyVista 切換）
venv/Scripts/python.exe main.py

# 整合版 LiDAR 控制程式（支援 fire 指令）
venv/Scripts/python.exe lidar_test/integrated_lidar_control.py

# PyVista 3D 渲染測試
venv/Scripts/python.exe demo/pyvista_basic_test.py

# 其他測試程式
venv/Scripts/python.exe lidar_test/LidarControl.py       # 基本控制程式
venv/Scripts/python.exe lidar_test/LidarControlV2.py     # 控制程式 V2
```

### 程式碼品質檢查
```bash
# 格式化程式碼
venv/Scripts/python.exe -m black .

# 檢查程式碼風格
venv/Scripts/python.exe -m flake8 . --max-line-length=120
```

### 打包發布
```bash
pyinstaller --onefile --add-data "etherInform.json;." --name "Lidar控制系統_v0.5.0" main.py
```

## 系統架構

### 核心模組
```
src/
├── controller/
│   └── lidar_controller.py    # UDP 通訊控制（端口 8880/8881）
├── data/
│   ├── data_processor.py      # 封包解析與點雲組裝
│   └── color_mapper.py        # 距離-顏色映射算法
├── gui/
│   ├── main_window.py         # 主介面（支援 matplotlib/PyVista 切換）
│   └── pyvista_viewer.py      # PyVista 3D 渲染器
├── monitor/
│   └── system_monitor.py      # 系統性能監控
└── test/
    └── test_open3d.py         # Open3D 測試

lidar_test/                    # 專用測試與控制程式目錄
├── integrated_lidar_control.py  # 整合版控制程式（支援 fire 指令）
├── LidarControl.py             # 基本控制程式
└── LidarControlV2.py           # 控制程式 V2

demo/                          # 示範與測試程式
└── pyvista_basic_test.py      # PyVista 基本功能測試
```

### 關鍵類別說明

- **LidarController** (src/controller/): UDP 通訊管理，處理控制指令（端口 8880）與數據接收（端口 8881）
- **LidarDataProcessor** (src/data/): 解析 "d"/"e" 類型封包，組裝 600x600 點雲矩陣
- **MainWindow** (src/gui/): 主介面框架，整合 matplotlib 與 PyVista 雙渲染引擎
- **PyVistaViewer** (src/gui/): PyVista 3D 渲染器，支援高效點雲視覺化
- **LiDARDataAnalyzer** (lidar_test/integrated_lidar_control.py): 處理 fire 指令和數據分析
- **DistanceColorMapper** (src/data/): 實現動態距離顏色映射算法

## 重要配置

### etherInform.json
```json
{
  "localIP": "192.168.2.194",    // 本機 IP
  "remoteIP": "192.168.2.10",    // LiDAR 設備 IP  
  "port": 8880,                   // 控制端口
  "dataPort": 8881               // 數據端口
}
```

### 數據規格
- **點雲格式**: NumPy array [X, Y, Z, 距離, 強度]
- **封包協議**: UDP "d" 封包 (0-299 點) / "e" 封包 (300-599 點)
- **坐標系統**: 右手笛卡爾坐標系，Z 軸向上
- **存儲路徑**: `data/saved_clouds/` 目錄

## PyVista 3D 渲染引擎

### 快速使用
```python
from src.gui.pyvista_viewer import PyVistaViewer

viewer = PyVistaViewer(parent_frame)
viewer.update_point_cloud(points, distances=distances)
viewer.set_point_size(3.0)
viewer.set_color_scheme('viridis')
```

### 特性
- 支援 100萬+ 點雲高效渲染
- 即時點選與區域選取
- 多線程安全 GUI 整合
- 基於 VTK 的專業 3D 效果

### 相關檔案
- `src/gui/pyvista_viewer.py` - 核心渲染器
- `demo/pyvista_basic_test.py` - 功能測試

## Fire 指令系統

### 主要程式
使用 `lidar_test/integrated_lidar_control.py` 進行 fire 指令測試：

```bash
venv/Scripts/python.exe lidar_test/integrated_lidar_control.py
```

### 支援指令
- **fire [數字]** - 開始激光掃描（例如：`fire 10`）
- **fire 0** - 檢查光斑後需要執行 `stopfire`
- **stopfire** - 停止激光發射
- **startlidar** - 完整啟動序列（stephomeup → startbldc → scanxy）
- **stoplidar** - 完整停止序列（scanxy 0 → stopbldc → stopfire）
- **help** - 顯示所有可用指令

### 測試流程
1. 輸入 `fire 10` - 檢查設備回應
2. 輸入 `fire 0` - 檢查是否有雷射光斑
3. 輸入 `stopfire` - 停止雷射（必要步驟）

## 開發提醒

### 網路設定
- 確認 `etherInform.json` IP 配置正確
- 檢查端口 8880/8881 未被占用

### Windows 環境注意
- 使用 `python` 而非 `python3`
- 路徑分隔符使用 `\` 或 `/`
- 虛擬環境啟動: `venv\Scripts\activate`

### 調試技巧
- GUI 日誌按鈕查看運行狀態
- UDP 封包監控使用 Wireshark
- 點雲數據檢查使用 Open3D 工具
- fire 指令測試回應格式檢查（二進制數據或文字回應）

### 依賴管理
核心依賴包括：
- PyVista 0.45.2 (3D 渲染)
- matplotlib 3.8.0 (2D 圖表)
- NumPy 1.24.3 (數值計算)
- tkinter/ttkthemes (GUI 框架)
- Open3D 0.19.0 (點雲處理)

### 系統要求
- Python 3.12
- Windows 環境（主要開發平台）
- 虛擬環境：使用 venv 管理依賴
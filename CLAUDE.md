# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 項目概述

基於 Python 3.12 的 LiDAR 控制與可視化系統，支援實時 3D 點雲顯示、數據保存與分析。系統提供 matplotlib 和 PyVista 雙引擎渲染，支援 UDP 通訊控制 LiDAR 設備。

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
# 使用虛擬環境執行（確保依賴正確）
venv/Scripts/python.exe main.py                    # 啟動主系統 GUI
venv/Scripts/python.exe demo/pyvista_basic_test.py # 測試 PyVista 3D 渲染

# 或先啟動虛擬環境再執行
python main.py                          # 啟動主系統 GUI
python demo/pyvista_basic_test.py      # 測試 PyVista 3D 渲染
```

### 程式碼品質檢查
```bash
# 安裝開發工具（若尚未安裝）
pip install black flake8

# 格式化程式碼
python -m black .

# 檢查程式碼風格
python -m flake8 . --max-line-length=120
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
```

### 關鍵類別說明

- **LidarController**: UDP 通訊管理，處理控制指令（端口 8880）與數據接收（端口 8881）
- **LidarDataProcessor**: 解析 "d"/"e" 類型封包，組裝 600x600 點雲矩陣
- **MainWindow**: 主介面框架，整合 matplotlib 與 PyVista 雙渲染引擎
- **DistanceColorMapper**: 實現動態距離顏色映射算法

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
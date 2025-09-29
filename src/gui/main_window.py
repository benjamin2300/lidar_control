import tkinter as tk
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from ttkthemes import ThemedTk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.gridspec import GridSpec
import numpy as np
from typing import Optional, Dict, Any
import socket
import threading
import matplotlib
import subprocess
import struct
import sys
import pyvista as pv
import time
from threading import Lock
import multiprocessing
import os
import gc
from datetime import datetime

matplotlib.rcParams["font.sans-serif"] = [
    "Microsoft JhengHei",
    "SimHei",
    "Arial Unicode MS",
    "sans-serif",
]
matplotlib.rcParams["axes.unicode_minus"] = False

from src.controller.lidar_controller import LidarController
from src.data.data_processor import LidarDataProcessor
from src.monitor.system_monitor import LidarMonitor
from src.data.color_mapper import DistanceColorMapper
from src.test.test_data_generator import TestDataGenerator

# PyVista 相關匯入 (可選)
try:
    from src.gui.pyvista_viewer import PyVistaViewer, PyVistaControlPanel

    PYVISTA_AVAILABLE = True
except ImportError:
    PYVISTA_AVAILABLE = False
    print("[主視窗] PyVista 未安裝或匯入失敗，將只使用 matplotlib 檢視器")


class MainWindow:
    def __init__(
        self,
        root: ThemedTk,
        controller: LidarController,
        processor: LidarDataProcessor,
        monitor: LidarMonitor,
    ):
        self.root = root
        self.controller = controller
        self.processor = processor
        self.monitor = monitor

        # 設置主視窗
        self.root.title("LiDAR 控制系統")
        self.root.geometry("1600x800")  # 增大寬度適應新的 12×5 圖表 + 300px 操作欄

        # 設置視窗最小大小，防止內容被擠壓
        self.root.minsize(1500, 700)

        # 設置安全退出處理
        self.root.protocol("WM_DELETE_WINDOW", self._safe_exit)

        # 3D圖表比例尺設定
        self.fixed_scale_enabled = False  # 是否啟用固定比例尺（預設關閉，以便初次載入時自動調整）
        self.x_range = [-10, 10]  # X軸範圍 (米)
        self.y_range = [-10, 10]  # Y軸範圍 (米)
        self.z_range = [-5, 15]  # Z軸範圍 (米)
        self.auto_adjust_range = False  # 是否根據數據自動調整範圍一次
        
        # 顯示比例選項設定
        self.display_aspect_ratio = "16:9"  # 預設使用 16:9 比例
        self.available_aspect_ratios = {
            "16:9": (16.0, 9.0),
            "4:3": (4.0, 3.0), 
            "1:1": (1.0, 1.0),
            "自適應": None  # None 表示根據數據自適應
        }

        # 點雲顯示設定
        self.point_size = 2.0  # 點雲大小設定 (已放大)

        # 初始化距離顏色映射器
        self.color_mapper = DistanceColorMapper()

        # 圖例狀態記錄（用於避免不必要的重繪）
        self.last_legend_info = None
        self.last_max_distance = None

        # 共享 colorbar 引用（用於清理）
        self.shared_colorbar = None

        # 角度範圍設定
        self.horizontal_range = [-30, 30]  # 水平角度範圍 (度)
        self.vertical_range = [-15, 15]  # 垂直角度範圍 (度)

        # 檢視器模式設定
        self.viewer_mode = "matplotlib"  # "matplotlib" 或 "pyvista"
        self.pyvista_viewer = None
        self.pyvista_control_panel = None
        self.matplotlib_active = True

        # 測試模式設定（新增）
        self.test_mode_active = False
        self.test_data_generator = None
        self.test_timer = None
        self.test_update_interval = 1000  # 毫秒
        
        # 移除有問題的穩定副本機制，恢復簡單的數據流

        # 創建主框架
        self.main_frame = ttk.Frame(self.root)
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 創建各個面板
        self._create_menu()
        self._create_status_bar()
        self._create_control_panel()
        self._create_visualization_panel()
        self._create_log_panel()

        # 設置定時更新
        self._schedule_updates()

        # 設定點雲刷新 callback
        self.controller.set_on_new_frame_callback(self.on_new_frame)

        self.log_buffer = []  # 儲存所有log訊息
        self.log_window = None
        self.log_text_widget = None

        # 初始化3D視圖顯示
        self._update_visualization()

    def _create_menu(self) -> None:
        """創建菜單欄"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        # 文件菜單
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="保存數據", command=self._save_data)
        file_menu.add_command(label="導出報告", command=self._export_report)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self._safe_exit)

        # 測試菜單（新增） - 暫時隱藏
        # test_menu = tk.Menu(menubar, tearoff=0)
        # menubar.add_cascade(label="測試", menu=test_menu)
        # test_menu.add_command(label="啟動測試模式", command=self._start_test_mode)
        # test_menu.add_command(label="停止測試模式", command=self._stop_test_mode)
        # test_menu.add_separator()
        
        # # 測試場景子菜單
        # scene_menu = tk.Menu(test_menu, tearoff=0)
        # test_menu.add_cascade(label="切換場景", menu=scene_menu)
        # scene_menu.add_command(label="平坦地面", command=lambda: self._set_test_scene("flat_ground"))
        # scene_menu.add_command(label="房間環境", command=lambda: self._set_test_scene("room_environment"))
        # scene_menu.add_command(label="球體物體", command=lambda: self._set_test_scene("sphere_objects"))
        # scene_menu.add_command(label="隨機點雲", command=lambda: self._set_test_scene("random_points"))
        # scene_menu.add_command(label="移動球體（圓形+8字軌跡）", command=lambda: self._set_test_scene("moving_objects"))
        # scene_menu.add_command(label="階梯", command=lambda: self._set_test_scene("stairs"))
        # scene_menu.add_command(label="圓柱體", command=lambda: self._set_test_scene("cylinder"))
        
        # test_menu.add_separator()
        # test_menu.add_command(label="測試設定", command=self._show_test_settings)

        # 設置菜單
        settings_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="設置", menu=settings_menu)
        settings_menu.add_command(label="網路設置", command=self._show_network_settings)
        settings_menu.add_command(label="掃描參數", command=self._show_scan_settings)
        settings_menu.add_command(label="數據格式", command=self._show_data_format_settings)
        settings_menu.add_separator()
        # settings_menu.add_command(label="3D視圖設置", command=self._show_3d_view_settings)  # 暫時隱藏
        settings_menu.add_command(
            label="顏色映射設置", command=self._show_color_mapping_settings
        )

        # 幫助菜單
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="幫助", menu=help_menu)
        help_menu.add_command(label="使用說明", command=self._show_help)
        help_menu.add_command(label="關於", command=self._show_about)

    def _create_status_bar(self) -> None:
        """創建狀態欄（合併連接與系統狀態）"""
        self.status_frame = ttk.Frame(self.main_frame)
        self.status_frame.pack(fill=tk.X, padx=5, pady=2)
        self.status_label = ttk.Label(self.status_frame, text="未連接", foreground="red")
        self.status_label.pack(side=tk.LEFT, padx=5)

    def _create_control_panel(self) -> None:
        """創建控制面板"""
        control_frame = ttk.LabelFrame(self.main_frame, text="控制面板")
        control_frame.pack(fill=tk.X, padx=5, pady=5)
        
        # 連接控制
        conn_frame = ttk.Frame(control_frame)
        conn_frame.pack(fill=tk.X, padx=5, pady=2)
        self.connect_btn = ttk.Button(
            conn_frame, text="連接", command=self._connect_device
        )
        self.connect_btn.pack(side=tk.LEFT, padx=5)
        self.disconnect_btn = ttk.Button(
            conn_frame, text="斷開", command=self._disconnect_device, state=tk.DISABLED
        )
        self.disconnect_btn.pack(side=tk.LEFT, padx=5)
        # 顯示日誌按鈕放在連接/斷開右側
        log_btn = ttk.Button(conn_frame, text="顯示日誌", command=self._show_log_window)
        log_btn.pack(side=tk.LEFT, padx=5)

        # 測試模式控制區域（新增） - 暫時隱藏
        # test_frame = ttk.LabelFrame(control_frame, text="測試模式", padding=10)
        # test_frame.pack(fill=tk.X, pady=5)

        # test_button_frame = ttk.Frame(test_frame)
        # test_button_frame.pack(fill=tk.X, pady=2)

        # self.start_test_btn = ttk.Button(
        #     test_button_frame, text="啟動測試", command=self._start_test_mode
        # )
        # self.start_test_btn.pack(side=tk.LEFT, padx=2)

        # self.stop_test_btn = ttk.Button(
        #     test_button_frame, text="停止測試", command=self._stop_test_mode, state=tk.DISABLED
        # )
        # self.stop_test_btn.pack(side=tk.LEFT, padx=2)

        # ttk.Button(
        #     test_button_frame, text="測試設定", command=self._show_test_settings
        # ).pack(side=tk.LEFT, padx=2)

        # 掃描控制區域
        scan_frame = ttk.LabelFrame(control_frame, text="掃描控制", padding=10)
        scan_frame.pack(fill=tk.X, pady=5)

        # 掃描按鈕
        button_frame1 = ttk.Frame(scan_frame)
        button_frame1.pack(fill=tk.X, pady=2)

        self.start_scan_btn = ttk.Button(
            button_frame1, text="開始掃描", command=self._start_scan
        )
        self.start_scan_btn.pack(side=tk.LEFT, padx=2)

        self.pause_scan_btn = ttk.Button(
            button_frame1, text="暫停", command=self._pause_scan
        )
        self.pause_scan_btn.pack(side=tk.LEFT, padx=2)
        self.pause_scan_btn.config(state=tk.DISABLED)

        self.resume_scan_btn = ttk.Button(
            button_frame1, text="恢復", command=self._resume_scan
        )
        self.resume_scan_btn.pack(side=tk.LEFT, padx=2)
        self.resume_scan_btn.config(state=tk.DISABLED)

        self.stop_scan_btn = ttk.Button(
            button_frame1, text="停止掃描", command=self._stop_scan
        )
        self.stop_scan_btn.pack(side=tk.LEFT, padx=2)
        self.stop_scan_btn.config(state=tk.DISABLED)

        # 角度設定按鈕
        button_frame2 = ttk.Frame(scan_frame)
        button_frame2.pack(fill=tk.X, pady=2)

        ttk.Button(button_frame2, text="設定角度範圍", command=self._set_angle_ranges).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(
            button_frame2, text="重置為預設角度", command=self._reset_angle_ranges
        ).pack(side=tk.LEFT, padx=2)

        # 點雲數據控制
        cloud_frame = ttk.Frame(control_frame)
        cloud_frame.pack(fill=tk.X, padx=5, pady=2)

        self.save_cloud_btn = ttk.Button(
            cloud_frame,
            text="保存當前點雲",
            command=self._save_current_cloud,
            state=tk.DISABLED,
        )
        self.save_cloud_btn.pack(side=tk.LEFT, padx=5)

        self.load_cloud_btn = ttk.Button(
            cloud_frame, text="載入點雲", command=self._load_cloud
        )
        self.load_cloud_btn.pack(side=tk.LEFT, padx=5)

        self.clear_loaded_btn = ttk.Button(
            cloud_frame,
            text="清除載入",
            command=self._clear_loaded_cloud,
            state=tk.DISABLED,
        )
        self.clear_loaded_btn.pack(side=tk.LEFT, padx=5)

    def _create_visualization_panel(self) -> None:
        """創建可視化面板"""
        vis_frame = ttk.LabelFrame(self.main_frame, text="數據可視化")
        vis_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 檢視器切換控制
        self._create_viewer_selector(vis_frame)

        # 創建主要內容框架
        content_frame = ttk.Frame(vis_frame)
        content_frame.pack(fill=tk.BOTH, expand=True)
        self.content_frame = content_frame  # 保存引用供後續使用

        # 左側：matplotlib圖表
        chart_frame = ttk.Frame(content_frame)
        chart_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 創建圖表（改用 GridSpec 佈局）
        self.fig = Figure(figsize=(12, 5))

        # 使用 GridSpec 創建佈局：2行2列
        # 第一行：3D圖 | 2D圖
        # 第二行：共享 colorbar（跨越兩列）
        self.gs = GridSpec(2, 2, figure=self.fig,
                          height_ratios=[20, 1],  # 圖表:colorbar = 20:1
                          width_ratios=[1, 1],     # 3D圖:2D圖 = 1:1
                          hspace=0.25,             # 行間距
                          wspace=0.3)              # 列間距

        self.canvas = FigureCanvasTkAgg(self.fig, master=chart_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # 創建子圖
        self.ax1 = self.fig.add_subplot(self.gs[0, 0], projection="3d")  # 3D 圖
        self.ax2 = self.fig.add_subplot(self.gs[0, 1])                   # 2D 圖
        self.cax = self.fig.add_subplot(self.gs[1, :])                   # 底部共享 colorbar 軸

        # 右側：顏色對照圖例和控制面板
        legend_frame = ttk.LabelFrame(content_frame, text="距離顏色對照", width=300)
        legend_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(5, 0))
        legend_frame.pack_propagate(False)

        # 顏色對照表
        self._create_color_legend(legend_frame)

        # 調整子圖佈局（移除 tight_layout，因為我們使用自定義 GridSpec）

        # 初始化matplotlib為預設檢視器
        self._setup_matplotlib_viewer()

        # 確保 matplotlib 專用控制項預設顯示
        self._show_matplotlib_view_settings()

    def _create_viewer_selector(self, parent_frame) -> None:
        """創建檢視器選擇器"""
        selector_frame = ttk.Frame(parent_frame)
        selector_frame.pack(fill=tk.X, padx=5, pady=2)

        ttk.Label(selector_frame, text="3D 檢視器:").pack(side=tk.LEFT, padx=5)

        # 檢視器選擇
        self.viewer_var = tk.StringVar(value="matplotlib")

        matplotlib_radio = ttk.Radiobutton(
            selector_frame,
            text="matplotlib (基礎)",
            variable=self.viewer_var,
            value="matplotlib",
            command=self._switch_to_matplotlib,
        )
        matplotlib_radio.pack(side=tk.LEFT, padx=5)

        if PYVISTA_AVAILABLE:
            pyvista_radio = ttk.Radiobutton(
                selector_frame,
                text="PyVista (進階)",
                variable=self.viewer_var,
                value="pyvista",
                command=self._switch_to_pyvista,
            )
            pyvista_radio.pack(side=tk.LEFT, padx=5)
        else:
            # PyVista 不可用時顯示提示
            unavailable_label = ttk.Label(
                selector_frame, text="PyVista (未安裝)", foreground="gray"
            )
            unavailable_label.pack(side=tk.LEFT, padx=5)

        # 檢視器狀態指示
        self.viewer_status_label = ttk.Label(
            selector_frame, text="目前：matplotlib", foreground="blue"
        )
        self.viewer_status_label.pack(side=tk.LEFT, padx=10)

    def _show_matplotlib_view_settings(self) -> None:
        """顯示 matplotlib 專用視圖設定"""
        if hasattr(self, "view_settings_frame"):
            self.view_settings_frame.pack(fill=tk.X, padx=5, pady=5)

    def _hide_matplotlib_view_settings(self) -> None:
        """隱藏 matplotlib 專用視圖設定"""
        if hasattr(self, "view_settings_frame"):
            self.view_settings_frame.pack_forget()

    def _setup_matplotlib_viewer(self) -> None:
        """設置 matplotlib 檢視器"""
        # 清空內容框架
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        # 左側：matplotlib圖表
        chart_frame = ttk.Frame(self.content_frame)
        chart_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 創建圖表（改用 GridSpec 佈局）
        self.fig = Figure(figsize=(12, 5))

        # 使用 GridSpec 創建佈局：2行2列
        # 第一行：3D圖 | 2D圖
        # 第二行：共享 colorbar（跨越兩列）
        self.gs = GridSpec(2, 2, figure=self.fig,
                          height_ratios=[20, 1],  # 圖表:colorbar = 20:1
                          width_ratios=[1, 1],     # 3D圖:2D圖 = 1:1
                          hspace=0.25,             # 行間距
                          wspace=0.3)              # 列間距

        self.canvas = FigureCanvasTkAgg(self.fig, master=chart_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # 創建子圖
        self.ax1 = self.fig.add_subplot(self.gs[0, 0], projection="3d")  # 3D 圖
        self.ax2 = self.fig.add_subplot(self.gs[0, 1])                   # 2D 圖
        self.cax = self.fig.add_subplot(self.gs[1, :])                   # 底部共享 colorbar 軸

        # 右側：顏色對照圖例和控制面板
        legend_frame = ttk.LabelFrame(self.content_frame, text="距離顏色對照", width=300)
        legend_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(5, 0))
        legend_frame.pack_propagate(False)

        # 顏色對照表
        self._create_color_legend(legend_frame)

        # 調整子圖佈局（移除 tight_layout，因為我們使用自定義 GridSpec）
        self.matplotlib_active = True

    def _setup_pyvista_viewer(self) -> None:
        """設置 PyVista 檢視器"""
        if not PYVISTA_AVAILABLE:
            messagebox.showerror("PyVista 錯誤", "PyVista 未安裝或不可用")
            return

        try:
            # 清空內容框架
            for widget in self.content_frame.winfo_children():
                widget.destroy()

            # 左側：PyVista 檢視器
            viewer_frame = ttk.Frame(self.content_frame)
            viewer_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

            # 右側：PyVista 控制面板 - 暫時隱藏
            # control_frame = ttk.LabelFrame(
            #     self.content_frame, text="PyVista 控制", width=250
            # )
            # control_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(5, 0))
            # control_frame.pack_propagate(False)

            # 創建 PyVista 檢視器，使用獨立的顏色映射
            self.pyvista_viewer = PyVistaViewer(viewer_frame)
            # self.pyvista_control_panel = PyVistaControlPanel(
            #     control_frame, self.pyvista_viewer
            # )

            self.matplotlib_active = False
            self._log_message("PyVista 檢視器已啟動")

            # 如果有當前數據，載入到 PyVista
            if self.processor.current_frame is not None:
                self._update_pyvista_with_current_data()

        except Exception as e:
            error_msg = f"PyVista 檢視器初始化失敗: {e}"
            self._log_message(error_msg)
            messagebox.showerror("PyVista 錯誤", error_msg)
            # 回退到 matplotlib
            self.viewer_var.set("matplotlib")
            self._switch_to_matplotlib()

    def _switch_to_matplotlib(self) -> None:
        """切換到 matplotlib 檢視器"""
        if self.viewer_mode == "matplotlib":
            return

        self.viewer_mode = "matplotlib"
        self.viewer_status_label.config(text="目前：matplotlib")

        # 更安全地關閉 PyVista
        if self.pyvista_viewer:
            try:
                print("[切換] 正在關閉 PyVista 檢視器...")
                
                # 確保顯式調用 close
                self.pyvista_viewer.close()
                
                # 額外的資源清理
                import gc
                gc.collect()  # 強制垃圾回收
                
                print("[PyVista] PyVista 檢視器已完全關閉")
            except Exception as e:
                print(f"[PyVista] 關閉時發生錯誤（可忽略）: {e}")
            finally:
                self.pyvista_viewer = None
                self.pyvista_control_panel = None
                print("[PyVista] 檢視器資源已清理")

        # 延遲更久讓資源釋放
        print("[切換] 延遲設置 matplotlib 檢視器...")
        self.root.after(200, self._setup_matplotlib_viewer_delayed)  # 增加到 200ms

    def _setup_matplotlib_viewer_delayed(self):
        """延遲設置 matplotlib（確保 PyVista 資源已釋放）"""
        try:
            print("[matplotlib] 開始設置 matplotlib 檢視器...")
            self._setup_matplotlib_viewer()
            self._show_matplotlib_view_settings()
            self.root.update()
            if self.processor.current_frame is not None:
                self._update_visualization()
            self._log_message("已切換到 matplotlib 檢視器")
            print("[matplotlib] matplotlib 檢視器設置完成")
        except Exception as e:
            print(f"[matplotlib] 設置失敗: {e}")
            import traceback

            print(f"[matplotlib] 堆疊追蹤: {traceback.format_exc()}")

    def _switch_to_pyvista(self) -> None:
        """切換到 PyVista 檢視器"""
        if self.viewer_mode == "pyvista":
            return

        self.viewer_mode = "pyvista"
        self.viewer_status_label.config(text="目前：PyVista")

        # 隱藏 matplotlib 專用視圖設定
        self._hide_matplotlib_view_settings()

        # 設置 PyVista 檢視器
        self._setup_pyvista_viewer()

        self._log_message("已切換到 PyVista 檢視器")

    def _update_pyvista_with_current_data(self) -> None:
        """將當前數據更新到 PyVista 檢視器（線程安全版本）"""
        
        # 添加更新頻率控制
        current_time = time.time()
        if hasattr(self, '_last_pyvista_update_time'):
            if current_time - self._last_pyvista_update_time < 0.1:  # 限制更新頻率為 10fps
                return
        self._last_pyvista_update_time = current_time
        
        # 檢查 PyVista 檢視器狀態
        if not self.pyvista_viewer:
            return
            
        # 檢查數據可用性
        data = self.processor.get_display_point_cloud()
        if data is None:
            return

        try:
            # 檢查 PyVista 檢視器是否仍然有效
            if (
                not hasattr(self.pyvista_viewer, "plotter")
                or self.pyvista_viewer.plotter is None
                or not self.pyvista_viewer._is_plotter_valid()
            ):
                print("[PyVista] 檢視器已關閉或無效，跳過更新")
                return

            # 數據預處理和驗證
            original_size = len(data)
            if original_size == 0:
                return
                
            print(f"[PyVista] 準備更新: {original_size} 個點")

            if data.shape[1] >= 6:
                # 真實掃描數據
                points = data[:, 0:3]  # XYZ
                distances = data[:, 3]  # 距離
            else:
                # 舊的測試數據，極座標轉換
                x_coords = data[:, 0] * np.cos(data[:, 1])
                y_coords = data[:, 0] * np.sin(data[:, 1])
                points = np.column_stack([x_coords, y_coords, data[:, 2]])
                distances = data[:, 3] if data.shape[1] > 3 else data[:, 0]

            # 驗證點雲數據
            if len(points) == 0 or not np.isfinite(points).all():
                print("[PyVista] 點雲數據無效，跳過更新")
                return

            # 使用 try-catch 包裝 PyVista 更新調用
            try:
                self.pyvista_viewer.update_point_cloud(points, distances=distances)
                print(f"[PyVista] 更新成功: {len(points)} 個點")
            except Exception as update_error:
                print(f"[PyVista] 點雲更新失敗: {update_error}")
                # 不重新拋出異常，讓程式繼續運行
                
        except Exception as e:
            print(f"[PyVista 錯誤] 數據更新失敗: {e}")
            import traceback
            print(f"[PyVista 錯誤] 堆疊追蹤: {traceback.format_exc()}")
            # 不重新拋出異常，防止主程式崩潰
            # 不要讓 PyVista 錯誤中斷整個程序

    def _create_color_legend(self, parent_frame) -> None:
        """創建顏色對照圖例"""
        # 圖例說明
        info_label = ttk.Label(
            parent_frame, text="動態距離顏色對照表", font=("Arial", 10, "bold")
        )
        info_label.pack(pady=5)

        # 當前比例尺狀態
        self.scale_info_label = ttk.Label(
            parent_frame,
            text=f"當前比例尺: {self.color_mapper.current_max_distance:.0f}米",
            font=("Arial", 8),
            foreground="blue",
        )
        self.scale_info_label.pack(pady=2)

        # 創建可滾動的顏色映射區域
        self.legend_frame = ttk.Frame(parent_frame)
        self.legend_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 初始創建顏色映射
        self._update_color_legend_display()
        
        # 確保初始化時一定有圖例顯示
        self.root.after(100, self._ensure_initial_legend)

        # 分隔線
        separator = ttk.Separator(parent_frame, orient="horizontal")
        separator.pack(fill=tk.X, padx=5, pady=10)

        # 3D 視圖設定區域 (matplotlib 專用)
        self.view_settings_frame = ttk.LabelFrame(
            parent_frame, text="3D 視圖設定 (matplotlib)"
        )
        self.view_settings_frame.pack(fill=tk.X, padx=5, pady=5)

        # 固定比例尺控制
        fixed_scale_frame = ttk.Frame(self.view_settings_frame)
        fixed_scale_frame.pack(fill=tk.X, padx=5, pady=2)

        self.fixed_scale_btn = ttk.Button(
            fixed_scale_frame, text="固定比例尺", command=self._toggle_fixed_scale
        )
        self.fixed_scale_btn.pack(side=tk.LEFT, padx=2)

        self.scale_status_label = ttk.Label(
            fixed_scale_frame, text="固定比例尺: 關閉", foreground="red"
        )
        self.scale_status_label.pack(side=tk.LEFT, padx=5)

        # 點雲大小控制
        size_frame = ttk.Frame(self.view_settings_frame)
        size_frame.pack(fill=tk.X, padx=5, pady=2)

        ttk.Label(size_frame, text="點雲大小:").pack(side=tk.LEFT, padx=(0, 3))

        # 實時點雲大小滑桿，縮短長度以適應面板寬度
        self.live_point_size_var = tk.DoubleVar(value=self.point_size)
        self.live_size_scale = ttk.Scale(
            size_frame,
            from_=0.1,
            to=5.0,
            variable=self.live_point_size_var,
            orient=tk.HORIZONTAL,
            length=100,
        )
        self.live_size_scale.pack(side=tk.LEFT, padx=(0, 3))

        # 當前數值顯示
        self.live_size_label = ttk.Label(
            size_frame, text=f"{self.point_size:.1f}", width=3
        )
        self.live_size_label.pack(side=tk.LEFT, padx=(0, 3))

        # 快速大小設定按鈕
        quick_size_frame = ttk.Frame(self.view_settings_frame)
        quick_size_frame.pack(fill=tk.X, padx=5, pady=2)

        # 設定固定寬度的按鈕，防止被邊界切掉
        ttk.Button(
            quick_size_frame,
            text="小",
            width=4,
            command=lambda: self._set_live_point_size(0.5),
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            quick_size_frame,
            text="中",
            width=4,
            command=lambda: self._set_live_point_size(1.0),
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            quick_size_frame,
            text="大",
            width=4,
            command=lambda: self._set_live_point_size(2.0),
        ).pack(side=tk.LEFT, padx=2)

        # 綁定滑桿變更事件以實時更新點雲大小
        def on_size_change(event=None):
            new_size = self.live_point_size_var.get()
            self.point_size = new_size
            self.live_size_label.config(text=f"{new_size:.1f}")
            # 實時更新顯示
            self._update_visualization()

        self.live_size_scale.bind("<Motion>", on_size_change)
        self.live_size_scale.bind("<ButtonRelease-1>", on_size_change)

        # 分隔線
        separator2 = ttk.Separator(parent_frame, orient="horizontal")
        separator2.pack(fill=tk.X, padx=5, pady=10)

        # 顏色映射設定按鈕
        color_settings_frame = ttk.LabelFrame(parent_frame, text="顏色映射設定")
        color_settings_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Button(
            color_settings_frame,
            text="設定顏色映射",
            command=self._show_color_mapping_settings,
        ).pack(pady=2)

        ttk.Button(
            color_settings_frame, text="比例尺設定", command=self._show_color_scale_dialog
        ).pack(pady=2)

        ttk.Button(
            color_settings_frame, text="重置為預設", command=self._reset_color_mapping
        ).pack(pady=2)

    def _update_color_legend_display(self) -> None:
        """更新顏色圖例顯示 - 優化版本，避免不必要的重繪"""
        # 檢查 legend_frame 是否存在且有效
        if not hasattr(self, 'legend_frame') or not self.legend_frame.winfo_exists():
            return
            
        # 獲取當前的顏色映射信息
        current_max_distance = self.color_mapper.current_max_distance

        # 根據模式獲取不同的圖例信息
        if self.color_mapper.gradient_mode:
            # 漸變模式：顯示說明文字，不顯示顏色方塊
            if current_max_distance > 0:
                # 生成智能刻度用於顯示範圍
                smart_ticks = self.color_mapper.generate_smart_ticks(current_max_distance)
                current_legend_info = [
                    ("漸變模式說明:", "text"),  # 純文字標題
                    ("", ""),  # 分隔行
                    (f"• 距離範圍: 0 - {current_max_distance:.1f} 公尺", "text"),
                    (f"• 刻度數量: {len(smart_ticks)} 個", "text"),
                    (f"• 刻度值: {smart_ticks[0]:.0f}, {smart_ticks[1]:.0f}, ..., {smart_ticks[-1]:.0f}m", "text"),
                    ("", ""),  # 分隔行
                    ("💡 顏色參考左側 matplotlib 圖表", "text")
                ]
            else:
                current_legend_info = [
                    ("漸變模式", "text"),
                    ("等待數據...", "text")
                ]
        else:
            # 離散模式：使用原有邏輯顯示顏色方塊
            current_legend_info = self.color_mapper.get_legend_info()

        # 如果沒有數據，創建一個默認的圖例顯示
        is_default_legend = False
        if not current_legend_info or current_max_distance == 0:
            if self.color_mapper.gradient_mode:
                current_legend_info = [
                    ("漸變模式", "text"),
                    ("等待數據...", "text"),
                    ("動態範圍調整", "text")
                ]
            else:
                current_legend_info = [
                    ("等待數據...", "lightgray"),
                    ("0-100m", "blue"),
                    ("100-200m", "green"),
                    ("200-300m", "yellow"),
                    ("300m+", "red")
                ]
            current_max_distance = 400.0  # 預設比例尺
            is_default_legend = True
        
        # 檢查是否需要更新
        is_first_time = self.last_max_distance is None

        # 從預設切換到實際數據時，一定要更新
        was_default = (self.last_max_distance == 400.0 and
                      self.last_legend_info and
                      len(self.last_legend_info) == 5 and
                      self.last_legend_info[0][0] == "等待數據...")

        switching_to_real_data = was_default and not is_default_legend

        # 距離顯著變化（但不在預設範圍內）
        distance_changed = (not is_first_time and
                          not was_default and
                          not is_default_legend and
                          abs(current_max_distance - self.last_max_distance) > 1.0)

        # 檢查模式是否變化
        mode_changed = (hasattr(self, '_last_gradient_mode') and
                       self._last_gradient_mode != self.color_mapper.gradient_mode)

        needs_update = is_first_time or switching_to_real_data or distance_changed or mode_changed
        
        if not needs_update:
            # 不需要更新，跳過重繪以避免閃爍
            return
            
        # 記錄當前狀態供下次比較
        self.last_legend_info = current_legend_info.copy() if current_legend_info else None
        self.last_max_distance = current_max_distance
        self._last_gradient_mode = self.color_mapper.gradient_mode

        # 清除舊的顯示
        for widget in self.legend_frame.winfo_children():
            widget.destroy()

        # 添加模式標題作為第一個項目
        mode_title = "漸變模式" if self.color_mapper.gradient_mode else "離散模式"
        title_frame = ttk.Frame(self.legend_frame)
        title_frame.pack(fill=tk.X, pady=(2, 8))
        title_label = ttk.Label(title_frame, text=f"🎨 {mode_title}",
                               font=("Arial", 9, "bold"))
        title_label.pack()

        # 更新比例尺信息
        if hasattr(self, "scale_info_label") and self.scale_info_label.winfo_exists():
            # 顯示實際比例尺，如果是預設值則顯示為預設
            if is_default_legend:
                scale_text = "當前比例尺: 預設 (400米)"
            else:
                scale_text = f"當前比例尺: {current_max_distance:.0f}米"
            self.scale_info_label.config(text=scale_text)

        # 創建顏色方塊和標籤
        for range_text, color in current_legend_info:
            range_frame = ttk.Frame(self.legend_frame)
            range_frame.pack(fill=tk.X, pady=1)

            # 處理分隔行（空白行）
            if range_text == "" and color == "":
                # 創建一個空的分隔行
                separator = ttk.Frame(range_frame, height=5)
                separator.pack(fill=tk.X)
                continue

            # 根據 color 類型決定顯示方式
            if color == "text":
                # 純文字模式：不顯示顏色方塊
                # 根據內容調整字體樣式
                if range_text.endswith(":") or range_text.startswith("漸變模式"):
                    font_style = ("Arial", 9, "bold")
                elif "💡" in range_text:
                    font_style = ("Arial", 8, "italic")
                elif range_text.startswith("•"):
                    font_style = ("Arial", 8)
                else:
                    font_style = ("Arial", 8)

                range_label = ttk.Label(range_frame, text=range_text, font=font_style)
                range_label.pack(side=tk.LEFT, padx=(5, 0))

            else:
                # 顏色方塊模式：顯示顏色方塊和標籤
                if color:
                    color_canvas = tk.Canvas(
                        range_frame, width=18, height=18, highlightthickness=0
                    )
                    color_canvas.pack(side=tk.LEFT, padx=(0, 5))

                    # 轉換顏色名稱為實際顏色
                    try:
                        color_canvas.create_rectangle(0, 0, 18, 18, fill=color, outline="black")
                    except tk.TclError:
                        color_canvas.create_rectangle(0, 0, 18, 18, fill="gray", outline="black")
                else:
                    # 無顏色時顯示空白對齊
                    spacer = ttk.Frame(range_frame, width=23)
                    spacer.pack(side=tk.LEFT)

                range_label = ttk.Label(range_frame, text=range_text, font=("Arial", 8))
                range_label.pack(side=tk.LEFT)
        
        # 強制刷新父容器布局
        self.legend_frame.update_idletasks()
        if hasattr(self.legend_frame, 'master') and self.legend_frame.master:
            self.legend_frame.master.update_idletasks()

    def _ensure_initial_legend(self) -> None:
        """確保程式啟動時有初始圖例顯示"""
        print("[DEBUG] 檢查初始圖例...")
        
        # 檢查是否已有圖例內容
        if hasattr(self, 'legend_frame') and self.legend_frame.winfo_exists():
            children = self.legend_frame.winfo_children()
            print(f"[DEBUG] legend_frame 子元件數量: {len(children)}")
            
            if len(children) == 0:
                print("[DEBUG] 強制創建初始圖例")
                # 強制重置狀態並更新
                self.last_legend_info = None
                self.last_max_distance = None
                self._update_color_legend_display()
            else:
                print("[DEBUG] 圖例已存在")
        else:
            print("[DEBUG] legend_frame 不存在")

    def _show_color_mapping_settings(self) -> None:
        """顯示顏色映射設定對話框"""
        self.color_mapper.show_color_mapping_dialog(self.root)
        # 重新更新可視化
        self._update_visualization()

    def _reset_color_mapping(self) -> None:
        """重置顏色映射為預設值"""
        self.color_mapper = DistanceColorMapper()
        self._log_message("已重置顏色映射為預設值")
        self._update_visualization()

    def _refresh_color_legend(self) -> None:
        """刷新顏色圖例顯示"""
        # 這裡可以實現重新刷新圖例的邏輯，或者重新創建整個面板
        pass

    def _show_color_scale_dialog(self) -> None:
        """顯示顏色比例尺設定對話框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("顏色比例尺設定")
        dialog.geometry("480x520")
        dialog.resizable(True, True)
        dialog.transient(self.root)
        dialog.grab_set()

        # 主框架，增加底部padding來確保按鈕有足夠空間
        main_frame = ttk.Frame(dialog)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)

        # 說明
        info_label = ttk.Label(
            main_frame, text="設定顏色映射的最大距離比例尺\n顏色區間會根據此設定自動調整", font=("Arial", 10)
        )
        info_label.pack(pady=10)

        # 當前狀態
        current_max = self.color_mapper.current_max_distance
        status_label = ttk.Label(
            main_frame, text=f"當前最大距離: {current_max:.1f}米", font=("Arial", 9)
        )
        status_label.pack(pady=5)

        # 比例尺設定
        scale_frame = ttk.LabelFrame(main_frame, text="比例尺設定")
        scale_frame.pack(fill=tk.X, pady=10)

        # 自動模式
        auto_var = tk.BooleanVar(value=True)
        auto_check = ttk.Checkbutton(scale_frame, text="自動根據數據調整比例尺", variable=auto_var)
        auto_check.pack(anchor=tk.W, padx=5, pady=5)

        # 手動設定
        manual_frame = ttk.Frame(scale_frame)
        manual_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Label(manual_frame, text="手動設定最大距離:").pack(side=tk.LEFT)
        max_distance_var = tk.DoubleVar(value=current_max)
        max_distance_entry = ttk.Entry(
            manual_frame, textvariable=max_distance_var, width=10
        )
        max_distance_entry.pack(side=tk.LEFT, padx=5)
        ttk.Label(manual_frame, text="米").pack(side=tk.LEFT)

        # 預設值按鈕
        preset_frame = ttk.Frame(scale_frame)
        preset_frame.pack(fill=tk.X, padx=5, pady=5)

        def set_preset(value):
            max_distance_var.set(value)
            auto_var.set(False)

        ttk.Button(preset_frame, text="200m", command=lambda: set_preset(200)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(preset_frame, text="500m", command=lambda: set_preset(500)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(preset_frame, text="1000m", command=lambda: set_preset(1000)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(preset_frame, text="2000m", command=lambda: set_preset(2000)).pack(
            side=tk.LEFT, padx=2
        )

        # 顏色預覽
        preview_frame = ttk.LabelFrame(main_frame, text="顏色區間預覽")
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        # 創建可滾動的顏色預覽框架
        canvas_frame = ttk.Frame(preview_frame)
        canvas_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 創建顏色預覽畫布
        self.preview_canvas = tk.Canvas(canvas_frame, height=150, bg="white")
        canvas_scrollbar = ttk.Scrollbar(
            canvas_frame, orient=tk.VERTICAL, command=self.preview_canvas.yview
        )
        self.preview_canvas.configure(yscrollcommand=canvas_scrollbar.set)

        self.preview_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        canvas_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def update_preview():
            # 清空畫布
            self.preview_canvas.delete("all")

            if auto_var.get():
                # 自動模式顯示
                self.preview_canvas.create_text(
                    10,
                    20,
                    anchor=tk.NW,
                    text="自動模式：顏色區間將根據實際數據動態調整",
                    font=("Arial", 10, "bold"),
                )
                self.preview_canvas.create_text(
                    10, 45, anchor=tk.NW, text="顏色順序（由近到遠）：", font=("Arial", 9)
                )

                # 顯示顏色圓圈和標籤
                colors = ["red", "orange", "yellow", "green", "blue"]
                color_names = ["紅色", "橙色", "黃色", "綠色", "藍色"]

                for i, (color, name) in enumerate(zip(colors, color_names)):
                    y_pos = 70 + i * 25
                    # 繪製顏色圓圈
                    self.preview_canvas.create_oval(
                        20,
                        y_pos - 8,
                        36,
                        y_pos + 8,
                        fill=color,
                        outline="black",
                        width=1,
                    )
                    # 顯示顏色名稱
                    self.preview_canvas.create_text(
                        45,
                        y_pos,
                        anchor=tk.W,
                        text=f"{name} (距離由近到遠)",
                        font=("Arial", 9),
                    )
            else:
                # 手動模式顯示
                max_dist = max_distance_var.get()
                interval_size = max_dist / 5

                self.preview_canvas.create_text(
                    10,
                    20,
                    anchor=tk.NW,
                    text=f"手動模式 (固定最大距離: {max_dist:.0f}m)",
                    font=("Arial", 10, "bold"),
                )

                colors = ["red", "orange", "yellow", "green", "blue"]
                color_names = ["紅色", "橙色", "黃色", "綠色", "藍色"]

                for i, (color, name) in enumerate(zip(colors, color_names)):
                    y_pos = 50 + i * 30
                    start = i * interval_size
                    end = (i + 1) * interval_size if i < 4 else max_dist

                    # 繪製顏色圓圈
                    self.preview_canvas.create_oval(
                        20,
                        y_pos - 10,
                        40,
                        y_pos + 10,
                        fill=color,
                        outline="black",
                        width=2,
                    )

                    # 顯示距離範圍
                    if i == 4:
                        range_text = f"{start:6.0f}m 以上"
                    else:
                        range_text = f"{start:6.0f}m - {end:6.0f}m"

                    self.preview_canvas.create_text(
                        50,
                        y_pos,
                        anchor=tk.W,
                        text=f"{name}: {range_text}",
                        font=("Arial", 9),
                    )

            # 更新畫布滾動區域
            self.preview_canvas.configure(scrollregion=self.preview_canvas.bbox("all"))

        # 綁定更新事件
        auto_var.trace("w", lambda *args: update_preview())
        max_distance_var.trace("w", lambda *args: update_preview())

        # 初始預覽
        update_preview()

        # 按鈕框架，確保在最底部並有足夠空間
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(15, 0))

        def apply_settings():
            if not auto_var.get():
                # 手動模式：設定固定的最大距離
                self.color_mapper.set_max_distance(max_distance_var.get())
                self._log_message(f"設定顏色比例尺最大距離為 {max_distance_var.get():.0f}米")
            else:
                self._log_message("啟用自動顏色比例尺模式")

            # 重新更新可視化
            self._update_visualization()
            dialog.destroy()

        # 按鈕間距增加，避免擠在一起
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(
            side=tk.RIGHT, padx=(5, 0)
        )
        ttk.Button(button_frame, text="應用", command=apply_settings).pack(
            side=tk.RIGHT, padx=(5, 5)
        )

    def _create_log_panel(self) -> None:
        pass  # 不再在主視窗顯示日誌

    def _schedule_updates(self) -> None:
        """排程定期更新顯示"""
        self._periodic_update()

    def _periodic_update(self) -> None:
        """定期更新顯示"""
        try:
            # 更新當前檢視器的顯示
            self._update_visualization()

            # 更新狀態信息
            self._update_status_display()

        except Exception as e:
            print(f"定期更新錯誤: {e}")
        finally:
            # 排程下次更新 (每1000毫秒，改善性能)
            update_interval = 1000 if self.viewer_mode == "matplotlib" else 500
            self.root.after(update_interval, self._periodic_update)

    def _update_status_display(self) -> None:
        """更新狀態顯示信息"""
        try:
            if hasattr(self, "processor") and self.processor:
                # 可以在這裡添加狀態信息更新
                pass
        except Exception as e:
            print(f"狀態更新錯誤: {e}")

    def _update_status(self) -> None:
        pass  # 不再自動定時更新

    def _update_visualization_thread_safe(self) -> None:
        """線程安全的可視化更新方法（在主線程中執行）"""
        try:
            self._update_visualization()
        except Exception as e:
            print(f"[GUI 錯誤] 可視化更新失敗: {e}")
            import traceback

            print(f"[GUI 錯誤] 堆疊追蹤: {traceback.format_exc()}")

    def _update_visualization(self) -> None:
        """更新可視化顯示 - 根據當前檢視器模式"""
        if self.viewer_mode == "pyvista" and self.pyvista_viewer:
            # 使用 PyVista 檢視器，添加崩潰檢測
            try:
                # 檢查 PyVista 檢視器是否還活著
                if not hasattr(self.pyvista_viewer, 'plotter') or self.pyvista_viewer.plotter is None:
                    raise Exception("PyVista plotter 已失效")
                    
                self._update_pyvista_with_current_data()
                return
            except Exception as pyvista_error:
                print(f"[安全機制] PyVista 更新失敗: {pyvista_error}")
                print("[安全機制] 自動切換到 matplotlib 模式")
                
                # 自動切換到 matplotlib 模式
                self.viewer_mode = "matplotlib"
                if hasattr(self, 'viewer_var'):
                    self.viewer_var.set("matplotlib")
                
                # 顯示通知
                try:
                    import tkinter.messagebox as messagebox
                    self.root.after(100, lambda: messagebox.showwarning(
                        "渲染器切換", 
                        "PyVista 渲染器發生問題，已自動切換到 matplotlib 模式"
                    ))
                except:
                    pass
                
                # 繼續使用 matplotlib 渲染
                pass

        # 使用 matplotlib 檢視器 (原有邏輯)
        if not hasattr(self, "ax1") or not hasattr(self, "ax2"):
            return

        # 清除舊圖
        self.ax1.clear()
        self.ax2.clear()

        # 設定基本的軸標籤和標題
        self.ax1.set_title("3D點雲")
        self.ax1.set_xlabel("X (m)")
        self.ax1.set_ylabel("Y (m)")
        self.ax1.set_zlabel("Z (m)")
        self.ax2.set_title("2D投影")

        # 使用 processor 方法獲取點雲數據
        data = self.processor.get_display_point_cloud()

        # 降採樣以改善性能（僅在 matplotlib 模式）
        if data is not None and self.viewer_mode == "matplotlib" and len(data) > 10000:
            # 每隔 N 個點取一個
            sample_rate = max(1, len(data) // 10000)
            original_size = len(data)
            data = data[::sample_rate]
            print(
                f"[性能優化] 點雲降採樣: {original_size} -> {len(data)} 點 (採樣率: 1/{sample_rate})"
            )

        # 如果有數據，繪製點雲
        colorbar_created = False
        if data is not None:
            if data.shape[1] >= 6:
                # 真實掃描數據，直接用XYZ - 使用新的顏色映射
                scatter_3d = self.color_mapper.plot_distance_colors(
                    self.ax1,
                    data[:, 3],
                    data[:, 0],  # 恢復：使用原始X座標（角度已在data_processor修正）
                    data[:, 1],
                    data[:, 2],
                    self.point_size,
                )
                scatter_2d = self.color_mapper.plot_distance_colors(
                    self.ax2, data[:, 3], data[:, 0], data[:, 1], None, self.point_size  # 恢復：使用原始X座標
                )

                # 在漸變模式下創建共享 colorbar
                if self.color_mapper.gradient_mode and scatter_3d is not None:
                    max_distance = np.max(data[:, 3]) * 1.1
                    smart_ticks = self.color_mapper.generate_smart_ticks(max_distance)

                    # 修正：安全移除舊的 colorbar，避免 KeyError
                    if hasattr(self, 'shared_colorbar') and self.shared_colorbar is not None:
                        try:
                            if hasattr(self.shared_colorbar, 'ax') and self.shared_colorbar.ax is not None:
                                self.shared_colorbar.remove()
                            self.shared_colorbar = None
                        except (KeyError, ValueError) as e:
                            print(f"[DEBUG] colorbar 移除警告: {e}")
                            self.shared_colorbar = None

                    # 修正：安全清空 colorbar 軸，避免 figure 引用問題
                    try:
                        if hasattr(self.cax, 'figure') and self.cax.figure is not None:
                            self.cax.clear()
                            self.cax.set_visible(True)
                        else:
                            print("[DEBUG] cax figure 為 None，重新初始化")
                            # 重新獲取 colorbar 軸
                            self.cax = self.fig.add_subplot(self.gs[1, :])
                    except (AttributeError, ValueError) as e:
                        print(f"[DEBUG] cax 清理警告: {e}")
                        # 重新創建 colorbar 軸
                        self.cax = self.fig.add_subplot(self.gs[1, :])

                    # 創建共享 colorbar（使用其中一個 scatter 對象即可）
                    self.shared_colorbar = plt.colorbar(scatter_3d, cax=self.cax,
                                                       label='距離 (m)', orientation='horizontal')
                    self.shared_colorbar.set_ticks(smart_ticks)
                    self.shared_colorbar.set_ticklabels([f'{tick:.1f}' for tick in smart_ticks])

                    colorbar_created = True

            else:
                # 舊的測試數據，極座標轉換 - 使用新的顏色映射
                x_coords = data[:, 0] * np.cos(data[:, 1])  # 恢復：使用原始極座標轉換
                y_coords = data[:, 0] * np.sin(data[:, 1])
                distances = data[:, 3]  # 假設第4列是距離

                scatter_3d = self.color_mapper.plot_distance_colors(
                    self.ax1, distances, x_coords, y_coords, data[:, 2], self.point_size
                )
                scatter_2d = self.color_mapper.plot_distance_colors(
                    self.ax2, distances, x_coords, y_coords, None, self.point_size
                )

                # 在漸變模式下創建共享 colorbar
                if self.color_mapper.gradient_mode and scatter_3d is not None:
                    max_distance = np.max(distances) * 1.1
                    smart_ticks = self.color_mapper.generate_smart_ticks(max_distance)

                    # 修正：安全移除舊的 colorbar，避免 KeyError
                    if hasattr(self, 'shared_colorbar') and self.shared_colorbar is not None:
                        try:
                            if hasattr(self.shared_colorbar, 'ax') and self.shared_colorbar.ax is not None:
                                self.shared_colorbar.remove()
                            self.shared_colorbar = None
                        except (KeyError, ValueError) as e:
                            print(f"[DEBUG] colorbar 移除警告: {e}")
                            self.shared_colorbar = None

                    # 修正：安全清空 colorbar 軸，避免 figure 引用問題
                    try:
                        if hasattr(self.cax, 'figure') and self.cax.figure is not None:
                            self.cax.clear()
                            self.cax.set_visible(True)
                        else:
                            print("[DEBUG] cax figure 為 None，重新初始化")
                            # 重新獲取 colorbar 軸
                            self.cax = self.fig.add_subplot(self.gs[1, :])
                    except (AttributeError, ValueError) as e:
                        print(f"[DEBUG] cax 清理警告: {e}")
                        # 重新創建 colorbar 軸
                        self.cax = self.fig.add_subplot(self.gs[1, :])

                    # 創建共享 colorbar（使用其中一個 scatter 對象即可）
                    self.shared_colorbar = plt.colorbar(scatter_3d, cax=self.cax,
                                                       label='距離 (m)', orientation='horizontal')
                    self.shared_colorbar.set_ticks(smart_ticks)
                    self.shared_colorbar.set_ticklabels([f'{tick:.1f}' for tick in smart_ticks])

                    colorbar_created = True

        # 如果沒有創建 colorbar，清理舊的（切換到離散模式或無數據時）
        if not colorbar_created:
            if hasattr(self, 'shared_colorbar') and self.shared_colorbar is not None:
                self.shared_colorbar.remove()
                self.shared_colorbar = None
            # 清空 colorbar 軸
            if hasattr(self, 'cax'):
                self.cax.clear()
                self.cax.set_visible(False)
        else:
            # 沒有數據時，顯示提示信息
            if self.fixed_scale_enabled:
                # 在3D空間中央顯示提示文字
                mid_x = sum(self.x_range) / 2
                mid_y = sum(self.y_range) / 2
                mid_z = sum(self.z_range) / 2
                self.ax1.text(
                    mid_x,
                    mid_y,
                    mid_z,
                    "等待數據...\n已設定固定比例尺",
                    fontsize=12,
                    ha="center",
                    va="center",
                    bbox=dict(boxstyle="round", facecolor="lightblue", alpha=0.7),
                )
            else:
                self.ax1.text(
                    0,
                    0,
                    0,
                    "等待數據...",
                    fontsize=12,
                    ha="center",
                    va="center",
                    bbox=dict(boxstyle="round", facecolor="lightgray", alpha=0.7),
                )

        # 處理比例尺設定（修復 3D 自動調整比例尺問題）

        if self.fixed_scale_enabled:
            self._apply_fixed_scale()
            # 顯示範圍信息在圖表上
            range_info = f"範圍: X[{self.x_range[0]:.0f}~{self.x_range[1]:.0f}] Y[{self.y_range[0]:.0f}~{self.y_range[1]:.0f}] Z[{self.z_range[0]:.0f}~{self.z_range[1]:.0f}]m"
            self.ax1.text2D(
                0.02,
                0.98,
                range_info,
                transform=self.ax1.transAxes,
                fontsize=8,
                verticalalignment="top",
                bbox=dict(boxstyle="round", facecolor="yellow", alpha=0.8),
            )
        else:
            # 自動調整比例尺模式（修復 3D 初次顯示不調整的問題）
            self._apply_auto_scale(data)

        # 添加座標箭頭（無論是否有數據都顯示）
        self._add_coordinate_arrows(self.ax1)

        # 更新顏色圖例顯示
        if hasattr(self, "legend_frame"):
            self._update_color_legend_display()

        # 只在 matplotlib 模式下更新畫布
        if hasattr(self, "fig") and hasattr(self, "canvas"):
            # 使用自定義 GridSpec 佈局，不需要 tight_layout
            self.canvas.draw()

    def _apply_fixed_scale(self):
        """應用固定的比例尺設定到3D圖表"""
        # 設定固定的軸範圍
        self.ax1.set_xlim(self.x_range)
        self.ax1.set_ylim(self.y_range)
        self.ax1.set_zlim(self.z_range)

        # 確保比例相等 (可選)
        # self.ax1.set_aspect('equal')  # 注意：3D圖中可能不支持

        # 關閉自動縮放
        self.ax1.set_autoscale_on(False)
        self.ax1.autoscale(enable=False)

        # 為 2D 投影也設定等比例顯示
        try:
            self.ax2.axis("equal")
        except:
            pass

    def _apply_auto_scale(self, data):
        """應用自動比例尺設定剰3D圖表（使用 16:9 長寬比）"""

        # 啟用自動縮放
        self.ax1.set_autoscale_on(True)
        self.ax1.autoscale(enable=True)
        self.ax2.set_autoscale_on(True)
        self.ax2.autoscale(enable=True)

        if data is not None and len(data) > 0:
            print(f"[DEBUG] 有數據，長度: {len(data)}, 維度: {data.shape}")

            # 根據數據計算合適的範圍
            if data.shape[1] >= 3:
                x_coords = data[:, 0]
                y_coords = data[:, 1]
                z_coords = data[:, 2]

                # 計算數據範圍
                x_min, x_max = np.min(x_coords), np.max(x_coords)
                y_min, y_max = np.min(y_coords), np.max(y_coords)
                z_min, z_max = np.min(z_coords), np.max(z_coords)

                print(
                    f"[DEBUG] 原始數據範圍 - X:[{x_min:.3f}, {x_max:.3f}], Y:[{y_min:.3f}, {y_max:.3f}], Z:[{z_min:.3f}, {z_max:.3f}]"
                )

                # 計算數據的實際範圍
                data_x_range = x_max - x_min
                data_y_range = y_max - y_min
                data_z_range = z_max - z_min

                print(f"[DEBUG] 數據實際範圍 - X:{data_x_range:.3f}, Y:{data_y_range:.3f}, Z:{data_z_range:.3f}")

                # 計算數據中心點
                x_center = (x_min + x_max) / 2
                y_center = (y_min + y_max) / 2
                z_center = (z_min + z_max) / 2

                # 根據選擇的顯示比例計算範圍
                aspect_setting = self.available_aspect_ratios.get(self.display_aspect_ratio)
                
                if aspect_setting is None:  # 自適應模式
                    print(f"[DEBUG] 使用自適應模式，根據數據範圍計算")
                    display_x_range = data_x_range * 1.2  # 加 20% 邊界
                    display_y_range = data_y_range * 1.2
                    if display_x_range == 0:
                        display_x_range = 10.0
                    if display_y_range == 0:
                        display_y_range = 10.0
                else:  # 固定比例模式
                    aspect_ratio = aspect_setting[0] / aspect_setting[1]
                    print(f"[DEBUG] 使用固定比例: {self.display_aspect_ratio} ({aspect_ratio:.2f})")
                    
                    # 根據數據範圍決定基準範圍
                    if data_x_range == 0 and data_y_range == 0:
                        # 無數據或單點數據
                        display_x_range = 10.0
                        display_y_range = display_x_range / aspect_ratio
                    elif data_x_range / data_y_range > aspect_ratio:
                        # X 軸範圍較大，以 X 為基準
                        display_x_range = data_x_range * 1.2  # 加 20% 邊界
                        display_y_range = display_x_range / aspect_ratio
                        print(f"[DEBUG] 以 X 軸為基準，{self.display_aspect_ratio} 比例")
                    else:
                        # Y 軸範圍較大，以 Y 為基準
                        display_y_range = data_y_range * 1.2  # 加 20% 邊界
                        display_x_range = display_y_range * aspect_ratio
                        print(f"[DEBUG] 以 Y 軸為基準，{self.display_aspect_ratio} 比例")

                # Z 軸範圍：使用實際數據 + 20% 邊界，但不超過 Y 軸範圍
                display_z_range = min(data_z_range * 1.2, display_y_range)
                if display_z_range == 0:
                    display_z_range = display_y_range * 0.5  # 預設 Z 軸為 Y 軸的一半

                print(f"[DEBUG] 顯示範圍 ({self.display_aspect_ratio}) - X:{display_x_range:.3f}, Y:{display_y_range:.3f}, Z:{display_z_range:.3f}")
                if aspect_setting:
                    actual_ratio = display_x_range/display_y_range
                    target_ratio = aspect_setting[0] / aspect_setting[1]
                    print(f"[DEBUG] 實際長寬比: {actual_ratio:.2f}:1 (目標 {self.display_aspect_ratio} = {target_ratio:.2f}:1)")
                else:
                    print(f"[DEBUG] 自適應模式，實際長寬比: {display_x_range/display_y_range:.2f}:1")

                # 計算顯示範圍
                x_lim = [x_center - display_x_range/2, x_center + display_x_range/2]
                y_lim = [y_center - display_y_range/2, y_center + display_y_range/2]
                z_lim = [z_center - display_z_range/2, z_center + display_z_range/2]

                print(f"[DEBUG] 最終軸範圍 - X:{x_lim}, Y:{y_lim}, Z:{z_lim}")

                # 設定 3D 視圖的軸範圍
                self.ax1.set_xlim(x_lim)
                self.ax1.set_ylim(y_lim)
                self.ax1.set_zlim(z_lim)

                # 設定 2D 視圖的軸範圍（使用相同的 X, Y 範圍）
                self.ax2.set_xlim(x_lim)
                self.ax2.set_ylim(y_lim)

                # 設定 3D 視圖的 16:9:h 長寬高比
                try:
                    if hasattr(self.ax1, "set_box_aspect"):
                        # 計算 3D 視圖的長寬高比
                        if aspect_setting:
                            width_ratio = aspect_setting[0]
                            height_ratio = aspect_setting[1] 
                            depth_ratio = display_z_range / display_x_range * width_ratio  # 轉換為相對比例
                            aspect_ratios = [width_ratio, height_ratio, depth_ratio]
                            print(f"[3D 比例尺] 設定 {self.display_aspect_ratio} 比例: {aspect_ratios}")
                        else:
                            # 自適應模式：使用實際數據比例
                            aspect_ratios = [display_x_range, display_y_range, display_z_range]
                            print(f"[3D 比例尺] 設定自適應比例: {aspect_ratios}")
                            
                        self.ax1.set_box_aspect(aspect_ratios)
                except Exception as e:
                    print(f"[3D 比例尺] 設定失敗: {e}")

                print(
                    f"[{self.display_aspect_ratio} 自動比例尺] 已設定範圍 - X:[{x_lim[0]:.2f}, {x_lim[1]:.2f}], Y:[{y_lim[0]:.2f}, {y_lim[1]:.2f}], Z:[{z_lim[0]:.2f}, {z_lim[1]:.2f}]"
                )
        else:
            # 無數據時使用預設的比例範圍
            default_x_range = 20.0
            aspect_setting = self.available_aspect_ratios.get(self.display_aspect_ratio)
            if aspect_setting:
                default_y_range = default_x_range / (aspect_setting[0] / aspect_setting[1])
            else:
                default_y_range = default_x_range  # 自適應模式使用正方形
            self.ax1.set_xlim([-default_x_range/2, default_x_range/2])
            self.ax1.set_ylim([-default_y_range/2, default_y_range/2])
            self.ax1.set_zlim([-default_y_range/2, default_y_range/2])
            self.ax2.set_xlim([-default_x_range/2, default_x_range/2])
            self.ax2.set_ylim([-default_y_range/2, default_y_range/2])

        # 移除 2D 投影的強制等比例設定（避免裁切數據）
        # self.ax2.axis("equal")  # 不再使用，以避免 2D 視圖裁切數據
        

        # 強制重新繪製以確保比例尺生效
        try:
            self.ax1.relim()  # 重新計算數據範圍
            self.ax1.autoscale_view()  # 自動調整視圖
            self.ax2.relim()
            self.ax2.autoscale_view()
        except Exception as e:
            print(f"[DEBUG] relim/autoscale_view 失敗: {e}")

    def _toggle_fixed_scale(self):
        """切換固定比例尺功能"""
        self.fixed_scale_enabled = not self.fixed_scale_enabled
        if self.fixed_scale_enabled:
            self.scale_status_label.config(text="固定比例尺: 開啟", foreground="green")
            self._log_message("已啟用固定比例尺")
        else:
            self.scale_status_label.config(text="固定比例尺: 關閉", foreground="red")
            self.ax1.set_autoscale_on(True)
            self.ax1.autoscale(enable=True)
            self._log_message("已關閉固定比例尺")

        # 立即重新繪製
        if self.processor.current_frame is not None:
            self._update_visualization()

    def _show_3d_view_settings(self):
        """顯示3D視圖設定對話框"""
        settings_window = tk.Toplevel(self.root)
        settings_window.title("3D視圖設定")
        settings_window.geometry("500x650")  # 增加視窗高度以容納新的設定
        settings_window.resizable(False, False)

        # 使視窗置中
        settings_window.transient(self.root)
        settings_window.grab_set()

        # 顯示比例選項設定
        aspect_frame = ttk.LabelFrame(settings_window, text="顯示比例設定")
        aspect_frame.pack(fill=tk.X, padx=10, pady=10)

        ttk.Label(aspect_frame, text="顯示比例:").pack(anchor=tk.W, padx=5, pady=(5, 0))
        
        self.aspect_var = tk.StringVar(value=self.display_aspect_ratio)
        aspect_combobox = ttk.Combobox(
            aspect_frame,
            textvariable=self.aspect_var,
            values=list(self.available_aspect_ratios.keys()),
            state="readonly",
            width=15
        )
        aspect_combobox.pack(anchor=tk.W, padx=5, pady=(0, 5))
        
        # 顯示比例說明
        aspect_info = ttk.Label(
            aspect_frame, 
            text="• 16:9: 適合寬螢幕顯示\n• 4:3: 傳統螢幕比例\n• 1:1: 正方形比例\n• 自適應: 根據數據範圍自動調整",
            font=('Arial', 9),
            foreground='gray'
        )
        aspect_info.pack(anchor=tk.W, padx=5, pady=(0, 5))

        # 固定比例尺開關
        scale_frame = ttk.LabelFrame(settings_window, text="比例尺設定")
        scale_frame.pack(fill=tk.X, padx=10, pady=10)

        self.scale_var = tk.BooleanVar(value=self.fixed_scale_enabled)
        scale_check = ttk.Checkbutton(
            scale_frame, text="啟用固定比例尺", variable=self.scale_var
        )
        scale_check.pack(anchor=tk.W, padx=5, pady=5)

        # 點雲大小設定
        point_size_frame = ttk.LabelFrame(settings_window, text="點雲顯示設定")
        point_size_frame.pack(fill=tk.X, padx=10, pady=10)

        # 點雲大小滑桿
        size_control_frame = ttk.Frame(point_size_frame)
        size_control_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Label(size_control_frame, text="點雲大小:").pack(side=tk.LEFT, padx=(0, 10))

        self.point_size_var = tk.DoubleVar(value=self.point_size)
        size_scale = ttk.Scale(
            size_control_frame,
            from_=0.1,
            to=10.0,
            variable=self.point_size_var,
            orient=tk.HORIZONTAL,
            length=200,
        )
        size_scale.pack(side=tk.LEFT, padx=(0, 10))

        # 顯示當前數值
        self.size_label = ttk.Label(size_control_frame, text=f"{self.point_size:.1f}")
        self.size_label.pack(side=tk.LEFT)

        # 綁定滑桿變更事件以實時更新數值顯示
        def update_size_label(event=None):
            self.size_label.config(text=f"{self.point_size_var.get():.1f}")

        size_scale.bind("<Motion>", update_size_label)
        size_scale.bind("<Button-1>", update_size_label)
        size_scale.bind("<ButtonRelease-1>", update_size_label)

        # 快速設定按鈕
        size_quick_frame = ttk.Frame(point_size_frame)
        size_quick_frame.pack(fill=tk.X, padx=5, pady=5)

        def set_point_size(size):
            self.point_size_var.set(size)
            update_size_label()

        ttk.Button(
            size_quick_frame, text="極小(0.1)", command=lambda: set_point_size(0.1)
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            size_quick_frame, text="小(0.5)", command=lambda: set_point_size(0.5)
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            size_quick_frame, text="中(1.0)", command=lambda: set_point_size(1.0)
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            size_quick_frame, text="大(2.0)", command=lambda: set_point_size(2.0)
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            size_quick_frame, text="特大(5.0)", command=lambda: set_point_size(5.0)
        ).pack(side=tk.LEFT, padx=2)

        # 軸範圍設定
        range_frame = ttk.LabelFrame(settings_window, text="軸範圍設定 (米)")
        range_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # X軸範圍
        x_frame = ttk.Frame(range_frame)
        x_frame.pack(fill=tk.X, padx=5, pady=2)
        ttk.Label(x_frame, text="X軸:").pack(side=tk.LEFT)
        self.x_min_var = tk.DoubleVar(value=self.x_range[0])
        self.x_max_var = tk.DoubleVar(value=self.x_range[1])
        ttk.Entry(x_frame, textvariable=self.x_min_var, width=8).pack(
            side=tk.LEFT, padx=(10, 2)
        )
        ttk.Label(x_frame, text="到").pack(side=tk.LEFT, padx=2)
        ttk.Entry(x_frame, textvariable=self.x_max_var, width=8).pack(
            side=tk.LEFT, padx=2
        )

        # Y軸範圍
        y_frame = ttk.Frame(range_frame)
        y_frame.pack(fill=tk.X, padx=5, pady=2)
        ttk.Label(y_frame, text="Y軸:").pack(side=tk.LEFT)
        self.y_min_var = tk.DoubleVar(value=self.y_range[0])
        self.y_max_var = tk.DoubleVar(value=self.y_range[1])
        ttk.Entry(y_frame, textvariable=self.y_min_var, width=8).pack(
            side=tk.LEFT, padx=(10, 2)
        )
        ttk.Label(y_frame, text="到").pack(side=tk.LEFT, padx=2)
        ttk.Entry(y_frame, textvariable=self.y_max_var, width=8).pack(
            side=tk.LEFT, padx=2
        )

        # Z軸範圍
        z_frame = ttk.Frame(range_frame)
        z_frame.pack(fill=tk.X, padx=5, pady=2)
        ttk.Label(z_frame, text="Z軸:").pack(side=tk.LEFT)
        self.z_min_var = tk.DoubleVar(value=self.z_range[0])
        self.z_max_var = tk.DoubleVar(value=self.z_range[1])
        ttk.Entry(z_frame, textvariable=self.z_min_var, width=8).pack(
            side=tk.LEFT, padx=(10, 2)
        )
        ttk.Label(z_frame, text="到").pack(side=tk.LEFT, padx=2)
        ttk.Entry(z_frame, textvariable=self.z_max_var, width=8).pack(
            side=tk.LEFT, padx=2
        )

        # 快速設定按鈕 - 重新設計為兩排
        quick_frame = ttk.LabelFrame(range_frame, text="快速設定")
        quick_frame.pack(fill=tk.X, padx=5, pady=10)

        # 第一排：小到中等範圍
        quick_frame1 = ttk.Frame(quick_frame)
        quick_frame1.pack(fill=tk.X, padx=5, pady=2)
        ttk.Button(
            quick_frame1,
            text="5m×5m×5m",
            command=lambda: self._set_quick_range(5, 5, 5),
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            quick_frame1,
            text="20m×20m×10m",
            command=lambda: self._set_quick_range(20, 20, 10),
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            quick_frame1,
            text="50m×50m×20m",
            command=lambda: self._set_quick_range(50, 50, 20),
        ).pack(side=tk.LEFT, padx=2)

        # 第二排：大範圍
        quick_frame2 = ttk.Frame(quick_frame)
        quick_frame2.pack(fill=tk.X, padx=5, pady=2)
        ttk.Button(
            quick_frame2,
            text="100m×100m×30m",
            command=lambda: self._set_quick_range(100, 100, 30),
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            quick_frame2,
            text="200m×200m×50m",
            command=lambda: self._set_quick_range(200, 200, 50),
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            quick_frame2,
            text="500m×500m×100m",
            command=lambda: self._set_quick_range(500, 500, 100),
        ).pack(side=tk.LEFT, padx=2)

        # 第三排：超大範圍
        quick_frame3 = ttk.Frame(quick_frame)
        quick_frame3.pack(fill=tk.X, padx=5, pady=2)
        ttk.Button(
            quick_frame3,
            text="1km×1km×200m",
            command=lambda: self._set_quick_range(1000, 1000, 200),
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            quick_frame3,
            text="2km×2km×300m",
            command=lambda: self._set_quick_range(2000, 2000, 300),
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            quick_frame3, text="自定義...", command=self._show_custom_range_dialog
        ).pack(side=tk.LEFT, padx=2)

        # 按鈕區域
        button_frame = ttk.Frame(settings_window)
        button_frame.pack(fill=tk.X, padx=10, pady=10)

        def apply_settings():
            # 更新顯示比例設定
            old_aspect_ratio = self.display_aspect_ratio
            self.display_aspect_ratio = self.aspect_var.get()
            
            self.fixed_scale_enabled = self.scale_var.get()
            self.point_size = self.point_size_var.get()  # 應用點雲大小設定
            self.x_range = [self.x_min_var.get(), self.x_max_var.get()]
            self.y_range = [self.y_min_var.get(), self.y_max_var.get()]
            self.z_range = [self.z_min_var.get(), self.z_max_var.get()]

            # 更新狀態標籤
            if self.fixed_scale_enabled:
                self.scale_status_label.config(text="固定比例尺: 開啟", foreground="green")
            else:
                self.scale_status_label.config(text="固定比例尺: 關閉", foreground="red")

            # 立即重新繪製（無論是否有數據都要更新）
            self._update_visualization()

            # 如果顯示比例改變了，記錄日誌
            if old_aspect_ratio != self.display_aspect_ratio:
                self._log_message(f"顯示比例已變更: {old_aspect_ratio} → {self.display_aspect_ratio}")

            self._log_message(
                f"3D視圖設定已更新: 顯示比例={self.display_aspect_ratio}, X={self.x_range}, Y={self.y_range}, Z={self.z_range}, 點雲大小={self.point_size}"
            )
            settings_window.destroy()

        ttk.Button(button_frame, text="應用", command=apply_settings).pack(
            side=tk.RIGHT, padx=5
        )
        ttk.Button(button_frame, text="取消", command=settings_window.destroy).pack(
            side=tk.RIGHT
        )

    def _set_quick_range(self, x_range, y_range, z_range):
        """設定快速範圍"""
        self.x_min_var.set(-x_range / 2)
        self.x_max_var.set(x_range / 2)
        self.y_min_var.set(-y_range / 2)
        self.y_max_var.set(y_range / 2)
        self.z_min_var.set(0)
        self.z_max_var.set(z_range)

    def _log_message(self, message: str) -> None:
        self.log_buffer.append(message)
        if self.log_text_widget is not None:
            self.log_text_widget.insert(tk.END, message + "\n")
            self.log_text_widget.see(tk.END)

    # 事件處理函數
    def _connect_device(self) -> None:
        """連接設備"""
        ctrl_ok = False
        data_ok = False
        try:
            # 嘗試綁定控制端口
            self.controller.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.controller.socket.bind(self.controller.local_addr)
            ctrl_ok = True
            # 嘗試綁定數據端口
            self.controller.data_socket = socket.socket(
                socket.AF_INET, socket.SOCK_DGRAM
            )
            self.controller.data_socket.bind((self.controller.local_addr[0], 8881))
            data_ok = True
            self.controller.connected = True
            self.controller.start_rx_thread()
            self.controller.data_rx_running = True
            self.controller.data_rx_thread = threading.Thread(
                target=self.controller._data_rx_loop
            )
            self.controller.data_rx_thread.daemon = True
            self.controller.data_rx_thread.start()
        except Exception as e:
            print(f"連接錯誤: {e}")
        # 狀態顯示
        if ctrl_ok and data_ok:
            self.status_label.config(text="已連接", foreground="green")
            self._log_message(
                f"[連接成功] 控制端口: {self.controller.local_addr} (8880) 數據端口: {self.controller.local_addr[0]}:8881"
            )
            self.connect_btn.config(state=tk.DISABLED)
            self.disconnect_btn.config(state=tk.NORMAL)
        elif not ctrl_ok:
            self.status_label.config(text="控制端口(8880)連接失敗", foreground="red")
            self._log_message(f"[連接失敗] 控制端口: {self.controller.local_addr} (8880)")
            self.connect_btn.config(state=tk.NORMAL)
            self.disconnect_btn.config(state=tk.DISABLED)
        elif not data_ok:
            self.status_label.config(text="數據端口(8881)連接失敗", foreground="red")
            self._log_message(f"[連接失敗] 數據端口: {self.controller.local_addr[0]}:8881")
            self.connect_btn.config(state=tk.NORMAL)
            self.disconnect_btn.config(state=tk.DISABLED)

    def _disconnect_device(self) -> None:
        self.controller.disconnect()
        self.status_label.config(text="未連接", foreground="red")
        self._log_message(
            f"[已斷開] 控制端口: {self.controller.local_addr} (8880) 數據端口: {self.controller.local_addr[0]}:8881"
        )
        self._log_message("設備已斷開")
        self.connect_btn.config(state=tk.NORMAL)
        self.disconnect_btn.config(state=tk.DISABLED)

    def _reset_system(self) -> None:
        pass  # 移除系統重置功能

    def _change_mode(self, event) -> None:
        pass  # 移除模式切換功能

    def _start_motors(self) -> None:
        pass  # 移除啟動馬達功能

    def _stop_motors(self) -> None:
        pass  # 移除停止馬達功能

    def _change_speed(self, value) -> None:
        pass  # 移除轉速調整功能

    def _start_scan(self) -> None:
        """開始掃描"""
        # 清除載入的點雲數據
        self.processor.clear_loaded_point_cloud()

        self.controller.start_data_transmission()
        self._log_message("[指令] 已發送開始掃描指令 (start_data_transmission)")

        # 更新按鈕狀態
        self.start_scan_btn.config(state=tk.DISABLED)
        self.pause_scan_btn.config(state=tk.NORMAL)
        self.resume_scan_btn.config(state=tk.DISABLED)
        self.stop_scan_btn.config(state=tk.NORMAL)
        self.save_cloud_btn.config(state=tk.DISABLED)
        self.clear_loaded_btn.config(state=tk.DISABLED)

    def _pause_scan(self) -> None:
        """暫停掃描"""
        self.processor.pause_scanning()
        self._log_message("[暫停] 掃描已暫停")

        # 更新按鈕狀態
        self.pause_scan_btn.config(state=tk.DISABLED)
        self.resume_scan_btn.config(state=tk.NORMAL)
        self.save_cloud_btn.config(state=tk.NORMAL)  # 暫停時可以保存當前點雲

    def _resume_scan(self) -> None:
        """恢復掃描"""
        self.processor.resume_scanning()
        self._log_message("[恢復] 掃描已恢復")

        # 更新按鈕狀態
        self.pause_scan_btn.config(state=tk.NORMAL)
        self.resume_scan_btn.config(state=tk.DISABLED)
        self.save_cloud_btn.config(state=tk.DISABLED)  # 恢復掃描時不能保存

    def _stop_scan(self) -> None:
        """停止掃描"""
        self.controller.stop_data_transmission()
        self.processor.resume_scanning()  # 確保狀態重置
        self._log_message("掃描已停止")

        # 更新按鈕狀態
        self.start_scan_btn.config(state=tk.NORMAL)
        self.pause_scan_btn.config(state=tk.DISABLED)
        self.resume_scan_btn.config(state=tk.DISABLED)
        self.stop_scan_btn.config(state=tk.DISABLED)
        self.save_cloud_btn.config(state=tk.DISABLED)
        self.load_cloud_btn.config(state=tk.NORMAL)  # 停止後可以載入點雲

    def _change_power(self, value) -> None:
        pass  # 移除雷射功率調整功能

    def _save_data(self) -> None:
        """保存當前點雲數據"""
        try:
            # 如果正在掃描但未暫停，提示需要先暫停
            if (
                self.processor.current_frame is not None
                and not self.processor.is_paused
            ):
                result = messagebox.askyesno("確認保存", "掃描正在進行中，建議先暫停再保存。\n是否繼續保存當前點雲數據？")
                if not result:
                    return

            if self.processor.current_frame is None:
                messagebox.showwarning("警告", "沒有當前點雲數據可保存")
                return

            # 臨時設置暫停狀態以允許保存
            was_paused = self.processor.is_paused
            if not was_paused:
                self.processor.is_paused = True

            try:
                filename = self.processor.save_current_point_cloud()
                self._log_message(f"當前點雲已保存到: {filename}")
                messagebox.showinfo("保存成功", f"當前點雲已保存到:\n{filename}")
            finally:
                # 恢復原始暫停狀態
                if not was_paused:
                    self.processor.is_paused = False

        except Exception as e:
            self._log_message(f"保存錯誤: {e}")
            messagebox.showerror("保存錯誤", f"保存時發生錯誤:\n{e}")

    def _export_report(self) -> None:
        """導出報告"""
        filename = self.monitor.export_status_report()
        if filename:
            self._log_message(f"報告已導出到: {filename}")
        else:
            messagebox.showwarning("警告", "沒有可導出的報告")

    def _show_network_settings(self) -> None:
        """顯示網路設置對話框"""
        # TODO: 實現網路設置對話框
        pass

    def _show_scan_settings(self) -> None:
        """顯示掃描設置對話框"""
        # TODO: 實現掃描設置對話框
        pass

    def _show_data_format_settings(self) -> None:
        """顯示數據格式設置對話框"""
        # TODO: 實現數據格式設置對話框
        pass

    def _show_help(self) -> None:
        """顯示幫助信息"""
        messagebox.showinfo(
            "使用說明",
            "LiDAR控制系統使用說明：\n\n"
            "1. 首先點擊'連接'按鈕連接設備\n"
            "2. 點擊'開始掃描'開始實時掃描\n"
            "3. 掃描過程中可以點擊'暫停'查看當前點雲\n"
            "4. 暫停時可以點擊'保存當前點雲'保存數據\n"
            "5. 點擊'恢復'繼續掃描或'停止掃描'結束\n"
            "6. 停止後可以'載入點雲'查看之前保存的數據\n"
            "7. 可以隨時導出系統報告",
        )

    def _show_about(self) -> None:
        """顯示關於信息"""
        messagebox.showinfo(
            "關於",
            "LiDAR控制系統\n"
            "版本：1.0.0\n"
            "開發日期：2024-03-17\n\n"
            "本系統用於控制LiDAR設備，\n"
            "支持實時數據採集和可視化。",
        )

    def on_new_frame(self, point_cloud):
        """處理新的點雲幀（在網路線程中調用）"""
        print(
            f"[DEBUG] on_new_frame 被呼叫, shape={point_cloud.shape if point_cloud is not None else 'None'}"
        )
        
        # 修正：移除記憶體密集的副本機制，直接使用原始數據
        self.processor.current_frame = point_cloud
        
        # 輕量級同步：只在需要時創建小型副本用於線程安全
        if point_cloud is not None and self.viewer_mode == "pyvista":
            # 僅為 PyVista 更新時創建臨時副本，不長期保存
            pass
        
        # 取得frame_id與點數
        frame_id = None
        if hasattr(self.controller, "current_frame_id"):
            frame_id = self.controller.current_frame_id
        n_points = point_cloud.shape[0] if point_cloud is not None else 0
        self._log_message(f"[掃描進度] 完成幀 frame_id={frame_id}，點數={n_points}")

        # 線程安全：將 GUI 更新調度到主線程
        # 避免直接在網路線程中更新 PyVista（會導致 OpenGL 上下文衝突）
        try:
            self.root.after_idle(self._update_visualization_thread_safe)
        except tk.TclError:
            # GUI 可能已經關閉，忽略錯誤
            print("[DEBUG] GUI 已關閉，跳過可視化更新")

    def _show_log_window(self):
        if self.log_window is not None and tk.Toplevel.winfo_exists(self.log_window):
            self.log_window.lift()
            return
        self.log_window = tk.Toplevel(self.root)
        self.log_window.title("系統日誌")
        self.log_window.geometry("600x400")
        self.log_text_widget = tk.Text(self.log_window, wrap=tk.WORD)
        self.log_text_widget.pack(fill=tk.BOTH, expand=True)
        for msg in self.log_buffer:
            self.log_text_widget.insert(tk.END, msg + "\n")
        self.log_text_widget.see(tk.END)
        scrollbar = ttk.Scrollbar(
            self.log_text_widget, command=self.log_text_widget.yview
        )
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text_widget.config(yscrollcommand=scrollbar.set)

        def on_close():
            window = self.log_window  # 保存窗口引用
            self.log_window = None  # 清除類屬性
            self.log_text_widget = None
            window.destroy()  # 使用保存的引用銷毀窗口

        self.log_window.protocol("WM_DELETE_WINDOW", on_close)

    def _add_coordinate_arrows(self, ax):
        """在3D圖上添加座標軸箭頭"""
        # 取得當前軸的範圍
        xlim = ax.get_xlim()
        ylim = ax.get_ylim()
        zlim = ax.get_zlim()
        # 計算箭頭長度（軸範圍的20%）
        arrow_length = 0.2
        max_range = max(xlim[1] - xlim[0], ylim[1] - ylim[0], zlim[1] - zlim[0])
        arrow_len = max_range * arrow_length
        # X軸箭頭（紅色）
        ax.quiver(
            0,
            0,
            0,
            arrow_len,
            0,
            0,
            color="red",
            arrow_length_ratio=0.1,
            linewidth=3,
            alpha=0.8,
        )
        ax.text(arrow_len * 1.1, 0, 0, "X", color="red", fontsize=14, fontweight="bold")
        # Y軸箭頭（綠色）
        ax.quiver(
            0,
            0,
            0,
            0,
            arrow_len,
            0,
            color="green",
            arrow_length_ratio=0.1,
            linewidth=3,
            alpha=0.8,
        )
        ax.text(
            0, arrow_len * 1.1, 0, "Y", color="green", fontsize=14, fontweight="bold"
        )
        # Z軸箭頭（藍色）
        ax.quiver(
            0,
            0,
            0,
            0,
            0,
            arrow_len,
            color="blue",
            arrow_length_ratio=0.1,
            linewidth=3,
            alpha=0.8,
        )
        ax.text(
            0, 0, arrow_len * 1.1, "Z", color="blue", fontsize=14, fontweight="bold"
        )

    def _show_custom_range_dialog(self):
        """顯示自定義範圍設定對話框"""
        custom_window = tk.Toplevel(self.root)
        custom_window.title("自定義範圍設定")
        custom_window.geometry("300x200")
        custom_window.resizable(False, False)
        custom_window.transient(self.root)
        custom_window.grab_set()

        # 範圍輸入
        main_frame = ttk.LabelFrame(custom_window, text="輸入範圍 (米)")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # XY範圍
        xy_frame = ttk.Frame(main_frame)
        xy_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(xy_frame, text="XY平面範圍:").pack(side=tk.LEFT)
        xy_var = tk.DoubleVar(value=500)
        ttk.Entry(xy_frame, textvariable=xy_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(xy_frame, text="米").pack(side=tk.LEFT)

        # Z範圍
        z_frame = ttk.Frame(main_frame)
        z_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(z_frame, text="Z軸高度:").pack(side=tk.LEFT)
        z_var = tk.DoubleVar(value=100)
        ttk.Entry(z_frame, textvariable=z_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(z_frame, text="米").pack(side=tk.LEFT)

        # 說明
        info_frame = ttk.Frame(main_frame)
        info_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(info_frame, text="XY範圍將設為 ±XY/2", font=("Arial", 8)).pack()
        ttk.Label(info_frame, text="Z範圍將設為 0 到 Z", font=("Arial", 8)).pack()

        # 按鈕
        button_frame = ttk.Frame(custom_window)
        button_frame.pack(fill=tk.X, padx=10, pady=10)

        def apply_custom():
            xy_range = xy_var.get()
            z_range = z_var.get()
            self._set_quick_range(xy_range, xy_range, z_range)
            custom_window.destroy()

        ttk.Button(button_frame, text="應用", command=apply_custom).pack(
            side=tk.RIGHT, padx=5
        )
        ttk.Button(button_frame, text="取消", command=custom_window.destroy).pack(
            side=tk.RIGHT
        )

    def _save_current_cloud(self) -> None:
        """保存當前點雲數據"""
        try:
            filename = self.processor.save_current_point_cloud()
            self._log_message(f"當前點雲已保存到: {filename}")
            messagebox.showinfo("保存成功", f"當前點雲已保存到:\n{filename}")
        except ValueError as e:
            self._log_message(f"保存失敗: {e}")
            messagebox.showwarning("保存失敗", str(e))
        except Exception as e:
            self._log_message(f"保存錯誤: {e}")
            messagebox.showerror("保存錯誤", f"保存時發生錯誤:\n{e}")

    def _load_cloud(self) -> None:
        """載入點雲數據"""
        from tkinter import filedialog

        filename = filedialog.askopenfilename(
            title="選擇要載入的點雲文件",
            initialdir="data/saved_clouds",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )

        if filename:
            try:
                self.processor.load_point_cloud(filename)
                self._log_message(f"已載入點雲數據: {filename}")
                messagebox.showinfo("載入成功", f"已載入點雲數據:\n{filename}")
                self.clear_loaded_btn.config(state=tk.NORMAL)
                # 更新顯示
                self._update_visualization()
                self.canvas.draw()
            except Exception as e:
                self._log_message(f"載入錯誤: {e}")
                messagebox.showerror("載入錯誤", f"載入時發生錯誤:\n{e}")

    def _clear_loaded_cloud(self) -> None:
        """清除載入的點雲數據"""
        self.processor.clear_loaded_point_cloud()
        self._log_message("已清除載入的點雲數據")
        self.clear_loaded_btn.config(state=tk.DISABLED)
        # 更新顯示
        self._update_visualization()
        self.canvas.draw()

    def _set_angle_ranges(self):
        """顯示角度範圍設置對話框"""
        angle_window = tk.Toplevel(self.root)
        angle_window.title("角度範圍設置")
        angle_window.geometry("300x200")
        angle_window.resizable(False, False)
        angle_window.transient(self.root)
        angle_window.grab_set()

        # 角度輸入
        main_frame = ttk.LabelFrame(angle_window, text="輸入角度範圍")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # 水平角度範圍
        horizontal_frame = ttk.Frame(main_frame)
        horizontal_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(horizontal_frame, text="水平角度範圍:").pack(side=tk.LEFT)
        self.horizontal_min_var = tk.DoubleVar(value=-30)
        self.horizontal_max_var = tk.DoubleVar(value=30)
        ttk.Entry(horizontal_frame, textvariable=self.horizontal_min_var, width=8).pack(
            side=tk.LEFT, padx=(10, 2)
        )
        ttk.Label(horizontal_frame, text="到").pack(side=tk.LEFT, padx=2)
        ttk.Entry(horizontal_frame, textvariable=self.horizontal_max_var, width=8).pack(
            side=tk.LEFT, padx=2
        )

        # 垂直角度範圍
        vertical_frame = ttk.Frame(main_frame)
        vertical_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(vertical_frame, text="垂直角度範圍:").pack(side=tk.LEFT)
        self.vertical_min_var = tk.DoubleVar(value=-15)
        self.vertical_max_var = tk.DoubleVar(value=15)
        ttk.Entry(vertical_frame, textvariable=self.vertical_min_var, width=8).pack(
            side=tk.LEFT, padx=(10, 2)
        )
        ttk.Label(vertical_frame, text="到").pack(side=tk.LEFT, padx=2)
        ttk.Entry(vertical_frame, textvariable=self.vertical_max_var, width=8).pack(
            side=tk.LEFT, padx=2
        )

        # 說明
        info_frame = ttk.Frame(main_frame)
        info_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(info_frame, text="水平角度範圍將設為 ±水平角度/2", font=("Arial", 8)).pack()
        ttk.Label(info_frame, text="垂直角度範圍將設為 0 到 垂直角度", font=("Arial", 8)).pack()

        # 按鈕
        button_frame = ttk.Frame(angle_window)
        button_frame.pack(fill=tk.X, padx=10, pady=10)

        def apply_angle_ranges():
            self.horizontal_range = [
                self.horizontal_min_var.get(),
                self.horizontal_max_var.get(),
            ]
            self.vertical_range = [
                self.vertical_min_var.get(),
                self.vertical_max_var.get(),
            ]

            # 發送角度設定指令到硬體（角度單位需要轉換為0.1度）
            try:
                h_start = int(self.horizontal_range[0] * 10)  # 轉換為0.1度單位
                h_end = int(self.horizontal_range[1] * 10)
                v_start = int(self.vertical_range[0] * 10)
                v_end = int(self.vertical_range[1] * 10)

                self.controller.set_scan_range(h_start, h_end)  # 設定水平掃描範圍
                self.controller.set_vertical_scan_range(v_start, v_end)  # 設定垂直掃描範圍

                self._log_message(
                    f"[角度設定] 水平: {self.horizontal_range[0]}° 到 {self.horizontal_range[1]}°"
                )
                self._log_message(
                    f"[角度設定] 垂直: {self.vertical_range[0]}° 到 {self.vertical_range[1]}°"
                )

            except Exception as e:
                self._log_message(f"[角度設定錯誤] {e}")

            angle_window.destroy()

        ttk.Button(button_frame, text="應用", command=apply_angle_ranges).pack(
            side=tk.RIGHT, padx=5
        )
        ttk.Button(button_frame, text="取消", command=angle_window.destroy).pack(
            side=tk.RIGHT
        )

    def _reset_angle_ranges(self):
        """重置為預設角度範圍"""
        self.horizontal_range = [-30, 30]
        self.vertical_range = [-15, 15]

        # 發送重置角度設定指令到硬體
        try:
            self.controller.set_scan_range(-300, 300)  # 水平: -30° 到 +30° (單位0.1度)
            self.controller.set_vertical_scan_range(
                -150, 150
            )  # 垂直: -15° 到 +15° (單位0.1度)

            self._log_message("[角度重置] 水平角度重置為 -30° 到 +30°")
            self._log_message("[角度重置] 垂直角度重置為 -15° 到 +15°")

        except Exception as e:
            self._log_message(f"[角度重置錯誤] {e}")

        self._update_visualization()

    def _set_live_point_size(self, size):
        """設定實時點雲大小"""
        self.live_point_size_var.set(size)
        self.point_size = size
        self.live_size_label.config(text=f"{size:.1f}")
        # 實時更新顯示
        self._update_visualization()

    def _safe_exit(self):
        """安全退出程式，確保所有資源正確釋放"""
        try:
            print("[程式退出] 開始清理資源...")
            
            # 停止測試模式
            if self.test_mode_active:
                self._stop_test_mode()
            
            # 關閉 PyVista 檢視器
            if self.pyvista_viewer:
                print("[程式退出] 正在關閉 PyVista...")
                self.pyvista_viewer.close()
                self.pyvista_viewer = None
                self.pyvista_control_panel = None
            
            # 斷開硬體連接
            if hasattr(self.controller, 'connected') and self.controller.connected:
                print("[程式退出] 正在斷開硬體連接...")
                self._disconnect_device()
            
            # 強制垃圾回收
            import gc
            gc.collect()
            
            print("[程式退出] 資源清理完成")
            
        except Exception as e:
            print(f"[程式退出] 清理資源時發生錯誤（可忽略）: {e}")
        
        finally:
            # 確保程式退出
            self.root.quit()
            self.root.destroy()

    # ===============================
    # 測試模式相關方法（新增）
    # ===============================
    
    def _start_test_mode(self) -> None:
        """啟動測試模式"""
        if self.test_mode_active:
            self._log_message("[測試模式] 已經在測試模式中")
            return
        
        try:
            print("[DEBUG] 開始啟動測試模式...")
            
            # 立即更新按鈕狀態 - 在任何可能失敗的操作之前
            self.start_test_btn.config(state=tk.DISABLED)
            self.stop_test_btn.config(state=tk.NORMAL)
            self.root.update_idletasks()  # 強制立即更新 UI
            
            print(f"[DEBUG] 按鈕狀態已更新 - start: {self.start_test_btn['state']}, stop: {self.stop_test_btn['state']}")
            
            # 初始化測試資料生成器
            if self.test_data_generator is None:
                self.test_data_generator = TestDataGenerator()
            
            self.test_mode_active = True
            print(f"[DEBUG] test_mode_active 設為: {self.test_mode_active}")
            
            # 停止真實硬體連接（如果有的話）
            if self.controller.connected:
                self._log_message("[測試模式] 斷開硬體連接以進入測試模式")
                self._disconnect_device()
            
            # 開始定時生成測試資料
            self._start_test_data_timer()
            
            self._log_message("[測試模式] 測試模式已啟動")
            self.status_label.config(text="測試模式 - 運行中", foreground="blue")
            
            print("[DEBUG] 測試模式啟動完成")
            
        except Exception as e:
            self._log_message(f"[測試模式] 啟動失敗: {e}")
            print(f"[DEBUG] 啟動測試模式失敗: {e}")
            
            # 如果啟動失敗，恢復按鈕狀態
            self.test_mode_active = False
            self.start_test_btn.config(state=tk.NORMAL)
            self.stop_test_btn.config(state=tk.DISABLED)
            self.root.update_idletasks()
    
    def _stop_test_mode(self) -> None:
        """停止測試模式"""
        if not self.test_mode_active:
            self._log_message("[測試模式] 目前不在測試模式中")
            return
        
        try:
            print("[DEBUG] 開始停止測試模式...")
            
            # 立即更新按鈕狀態
            self.start_test_btn.config(state=tk.NORMAL)
            self.stop_test_btn.config(state=tk.DISABLED)
            self.root.update_idletasks()  # 強制立即更新 UI
            
            print(f"[DEBUG] 按鈕狀態已更新 - start: {self.start_test_btn['state']}, stop: {self.stop_test_btn['state']}")
            
            self.test_mode_active = False
            print(f"[DEBUG] test_mode_active 設為: {self.test_mode_active}")
            
            # 停止定時器
            if self.test_timer:
                self.root.after_cancel(self.test_timer)
                self.test_timer = None
            
            self._log_message("[測試模式] 測試模式已停止")
            self.status_label.config(text="待機中", foreground="gray")
            
            print("[DEBUG] 測試模式停止完成")
            
        except Exception as e:
            self._log_message(f"[測試模式] 停止失敗: {e}")
            print(f"[DEBUG] 停止測試模式失敗: {e}")
    
    def _set_test_scene(self, scene_name: str) -> None:
        """設定測試場景"""
        if self.test_data_generator is None:
            self.test_data_generator = TestDataGenerator()
        
        self.test_data_generator.set_scene(scene_name)
        
        # 場景中文名稱映射
        scene_names = {
            "flat_ground": "平坦地面",
            "room_environment": "房間環境", 
            "sphere_objects": "球體物體",
            "random_points": "隨機點雲",
            "moving_objects": "移動球體（圓形+8字軌跡）",
            "stairs": "階梯",
            "cylinder": "圓柱體"
        }
        
        chinese_name = scene_names.get(scene_name, scene_name)
        self._log_message(f"[測試模式] 切換到場景: {chinese_name}")
        
        # 如果正在測試模式，立即生成新場景
        if self.test_mode_active:
            self._generate_test_data()
    
    def _start_test_data_timer(self) -> None:
        """開始測試資料定時生成"""
        if self.test_mode_active:
            self._generate_test_data()
            # 設定下次執行
            self.test_timer = self.root.after(self.test_update_interval, self._start_test_data_timer)
    
    def _generate_test_data(self) -> None:
        """生成一幀測試資料"""
        if not self.test_mode_active or self.test_data_generator is None:
            return
        
        try:
            # 生成點雲資料
            point_cloud = self.test_data_generator.generate_point_cloud()
            
            if point_cloud is not None and len(point_cloud) > 0:
                # 直接更新 processor，移除記憶體密集的副本機制
                self.processor.current_frame = point_cloud
                
                # 更新視覺化（線程安全）
                self.root.after_idle(self._update_visualization_thread_safe)
                
        except Exception as e:
            self._log_message(f"[測試模式] 生成資料失敗: {e}")
    
    def _show_test_settings(self) -> None:
        """顯示測試設定對話框"""
        if self.test_data_generator is None:
            self.test_data_generator = TestDataGenerator()
        
        # 創建設定視窗
        settings_window = tk.Toplevel(self.root)
        settings_window.title("測試模式設定")
        settings_window.geometry("400x500")
        settings_window.transient(self.root)
        settings_window.grab_set()
        
        # 主框架
        main_frame = ttk.Frame(settings_window)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 更新頻率設定
        freq_frame = ttk.LabelFrame(main_frame, text="更新頻率", padding=10)
        freq_frame.pack(fill=tk.X, pady=(0, 10))
        
        freq_var = tk.IntVar(value=self.test_update_interval)
        freq_scale = ttk.Scale(freq_frame, from_=50, to=1000, orient=tk.HORIZONTAL, variable=freq_var)
        freq_scale.pack(fill=tk.X)
        
        freq_label = ttk.Label(freq_frame, text=f"更新間隔: {freq_var.get()} 毫秒")
        freq_label.pack()
        
        def update_freq_label(*args):
            freq_label.config(text=f"更新間隔: {freq_var.get()} 毫秒")
        freq_var.trace('w', update_freq_label)
        
        # 雜訊設定
        noise_frame = ttk.LabelFrame(main_frame, text="雜訊等級", padding=10)
        noise_frame.pack(fill=tk.X, pady=(0, 10))
        
        noise_var = tk.DoubleVar(value=self.test_data_generator.noise_level)
        noise_scale = ttk.Scale(noise_frame, from_=0.0, to=1.0, orient=tk.HORIZONTAL, variable=noise_var)
        noise_scale.pack(fill=tk.X)
        
        noise_label = ttk.Label(noise_frame, text=f"雜訊等級: {noise_var.get():.2f}")
        noise_label.pack()
        
        def update_noise_label(*args):
            noise_label.config(text=f"雜訊等級: {noise_var.get():.2f}")
        noise_var.trace('w', update_noise_label)
        
        # 缺失點設定
        missing_frame = ttk.LabelFrame(main_frame, text="缺失點比例", padding=10)
        missing_frame.pack(fill=tk.X, pady=(0, 10))
        
        missing_var = tk.DoubleVar(value=self.test_data_generator.missing_points_ratio)
        missing_scale = ttk.Scale(missing_frame, from_=0.0, to=0.3, orient=tk.HORIZONTAL, variable=missing_var)
        missing_scale.pack(fill=tk.X)
        
        missing_label = ttk.Label(missing_frame, text=f"缺失點比例: {missing_var.get():.2f}")
        missing_label.pack()
        
        def update_missing_label(*args):
            missing_label.config(text=f"缺失點比例: {missing_var.get():.2f}")
        missing_var.trace('w', update_missing_label)
        
        # 場景資訊
        info_frame = ttk.LabelFrame(main_frame, text="目前場景資訊", padding=10)
        info_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        info_text = tk.Text(info_frame, height=8, wrap=tk.WORD)
        info_scrollbar = ttk.Scrollbar(info_frame, orient=tk.VERTICAL, command=info_text.yview)
        info_text.configure(yscrollcommand=info_scrollbar.set)
        
        info_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        info_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 更新場景資訊
        scene_info = self.test_data_generator.get_scene_info()
        info_content = "\n".join([f"{key}: {value}" for key, value in scene_info.items()])
        info_text.insert(tk.END, info_content)
        info_text.config(state=tk.DISABLED)
        
        # 按鈕框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X)
        
        def apply_settings():
            self.test_update_interval = freq_var.get()
            self.test_data_generator.set_noise_level(noise_var.get())
            self.test_data_generator.set_missing_points_ratio(missing_var.get())
            self._log_message("[測試設定] 設定已套用")
            settings_window.destroy()
        
        def cancel_settings():
            settings_window.destroy()
        
        ttk.Button(button_frame, text="套用", command=apply_settings).pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(button_frame, text="取消", command=cancel_settings).pack(side=tk.RIGHT)

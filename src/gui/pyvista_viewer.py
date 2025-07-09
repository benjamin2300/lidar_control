"""
PyVista 3D 點雲檢視器模組
提供進階的 3D 點雲可視化功能，整合到 Tkinter GUI 中
"""

import numpy as np
import pyvista as pv
import pyvistaqt as pvqt
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Optional, Dict, Any, Callable
import threading
import time
from datetime import datetime


class PyVistaViewer:
    """PyVista 3D 點雲檢視器類別"""
    
    def __init__(self, parent_frame: tk.Frame):
        """
        初始化 PyVista 檢視器
        
        Args:
            parent_frame: Tkinter 父框架
        """
        self.parent_frame = parent_frame
        self.plotter = None
        self.current_point_cloud = None
        self.current_mesh = None
        
        # 顯示設定
        self.point_size = 2.0
        self.max_display_points = 200000  # 最大顯示點數
        self.color_scheme = 'viridis'
        self.background_color = 'white'
        
        # 互動功能設定
        self.picking_enabled = False
        self.measurement_mode = False
        self.selected_points = []
        
        # 回調函數
        self.on_point_picked = None
        self.on_area_selected = None
        
        # 多線程安全
        self._update_lock = threading.Lock()
        self._is_updating = False
        self._offline_mode = False
        self._standalone_mode = False
        
        self._setup_viewer()
        
    def _setup_viewer(self):
        """設置 PyVista 檢視器"""
        try:
            # 在 Windows 環境強制嘗試 Qt 模式
            import os
            import platform
            
            # 檢測 Qt 可用性
            qt_available = False
            try:
                import PyQt5.QtCore
                import pyvistaqt
                qt_available = True
                print("[PyVista] 檢測到 PyQt5 和 pyvistaqt")
            except ImportError as e:
                print(f"[PyVista] Qt 匯入失敗: {e}")
                
            if qt_available and platform.system() == "Windows":
                try:
                    print("[PyVista] 嘗試創建 Qt 背景繪製器...")
                    # 設定 Qt 平台
                    os.environ.setdefault('QT_QPA_PLATFORM', 'windows')
                    
                    # 使用 BackgroundPlotter 避免 OpenGL 上下文問題
                    self.plotter = pvqt.BackgroundPlotter(
                        window_size=[800, 600],
                        off_screen=False,
                        show=False,
                        auto_update=True
                    )
                    print("[PyVista] Qt 背景模式成功啟動")
                    self._offline_mode = False
                    self._qt_mode = True
                except Exception as qt_error:
                    print(f"[PyVista] Qt 背景繪製器失敗: {qt_error}")
                    print("[PyVista] 嘗試標準 Qt 獨立視窗模式...")
                    try:
                        # 嘗試標準獨立視窗模式，避免多線程問題
                        self.plotter = pv.Plotter(
                            window_size=[800, 600],
                            off_screen=False
                        )
                        self._offline_mode = False
                        self._standalone_mode = True
                        self._qt_mode = False
                    except Exception as standalone_error:
                        print(f"[PyVista] 獨立模式也失敗: {standalone_error}")
                        print("[PyVista] 使用離線模式...")
                        self.plotter = pv.Plotter(off_screen=True, window_size=[800, 600])
                        self._offline_mode = True
                        self._qt_mode = False
            else:
                print("[PyVista] 使用離線模式 (Qt 不可用或非 Windows 環境)")
                self.plotter = pv.Plotter(off_screen=True, window_size=[800, 600])
                self._offline_mode = True
            
            # 設定背景和主題
            self.plotter.set_background(self.background_color)
            
            # 添加座標軸
            self.plotter.add_axes(
                xlabel='X (m)',
                ylabel='Y (m)', 
                zlabel='Z (m)',
                line_width=3,
                labels_off=False
            )
            
            # 設定相機視角
            self.plotter.view_isometric()
            
            # 嵌入到 Tkinter 框架
            if self._offline_mode:
                self._setup_offline_placeholder()
            elif hasattr(self, '_standalone_mode') and self._standalone_mode:
                self._setup_standalone_mode()
            else:
                self._embed_to_tkinter()
            
            print("[PyVista] 檢視器初始化完成")
            
        except Exception as e:
            print(f"[PyVista] 初始化錯誤: {e}")
            messagebox.showerror("PyVista 錯誤", f"PyVista 檢視器初始化失敗:\n{e}")
            
    def _embed_to_tkinter(self):
        """將 PyVista 檢視器嵌入到 Tkinter 框架"""
        try:
            # 獲取 PyVista 的 Qt 窗口
            if hasattr(self.plotter, 'app_window'):
                # 這裡需要使用 Qt 到 Tkinter 的橋接
                # 由於直接嵌入比較複雜，我們先創建一個佔位符
                placeholder_label = ttk.Label(
                    self.parent_frame, 
                    text="PyVista 3D 檢視器\n(點擊「顯示3D視窗」開啟獨立視窗)",
                    justify=tk.CENTER,
                    font=('Arial', 12)
                )
                placeholder_label.pack(fill=tk.BOTH, expand=True)
                
                # 不在初始化時自動顯示，改為用戶手動觸發
                print("[PyVista] 已準備好，請手動開啟 3D 視窗")
                
        except Exception as e:
            print(f"[PyVista] 嵌入錯誤: {e}")
            
    def _setup_offline_placeholder(self):
        """設置離線模式佔位符"""
        try:
            placeholder_label = ttk.Label(
                self.parent_frame, 
                text="PyVista 3D 檢視器 (離線模式)\n"
                     "由於 Qt 綁定問題，PyVista 運行在離線模式\n"
                     "點雲數據會在後台處理\n\n"
                     "要啟用完整功能，請安裝：\n"
                     "pip install PyQt5 PyQt5-tools",
                justify=tk.CENTER,
                font=('Arial', 8),
                foreground="orange"
            )
            placeholder_label.pack(fill=tk.X, pady=5)
            
            # 添加截圖按鈕
            screenshot_btn = ttk.Button(
                self.parent_frame,
                text="生成截圖",
                command=self._offline_screenshot
            )
            screenshot_btn.pack(fill=tk.X, padx=10, pady=5)
            
        except Exception as e:
            print(f"[PyVista] 離線模式設置錯誤: {e}")
            
    def _offline_screenshot(self):
        """離線模式截圖"""
        try:
            filename = self.take_screenshot()
            if filename:
                messagebox.showinfo("截圖完成", f"PyVista 離線渲染截圖已保存:\n{filename}")
        except Exception as e:
            print(f"[PyVista] 離線截圖錯誤: {e}")
            messagebox.showerror("截圖錯誤", f"截圖失敗: {e}")
            
    def _setup_standalone_mode(self):
        """設置獨立視窗模式"""
        try:
            placeholder_label = ttk.Label(
                self.parent_frame, 
                text="PyVista 3D 檢視器 (獨立視窗模式)\n"
                     "載入數據後點擊「顯示 3D 視窗」開啟",
                justify=tk.CENTER,
                font=('Arial', 9),
                foreground="blue"
            )
            placeholder_label.pack(fill=tk.X, pady=10)
            
            # 添加控制按鈕 - 垂直排列
            button_frame = ttk.Frame(self.parent_frame)
            button_frame.pack(fill=tk.X, padx=10)
            
            ttk.Button(
                button_frame,
                text="顯示 3D 視窗",
                command=self._show_standalone_window
            ).pack(fill=tk.X, pady=2)
            
            ttk.Button(
                button_frame,
                text="生成截圖",
                command=self._offline_screenshot
            ).pack(fill=tk.X, pady=2)
            
        except Exception as e:
            print(f"[PyVista] 獨立模式設置錯誤: {e}")
            
    def _show_standalone_window(self):
        """顯示獨立 PyVista 視窗"""
        try:
            # 檢查 plotter 是否需要重新創建
            need_recreate = False
            
            if not self.plotter:
                need_recreate = True
                print("[PyVista] plotter 不存在，需要創建")
            elif hasattr(self.plotter, 'ren_win') and not self.plotter.ren_win:
                need_recreate = True
                print("[PyVista] plotter 已關閉，需要重新創建")
            elif not hasattr(self.plotter, 'ren_win'):
                need_recreate = True
                print("[PyVista] plotter 狀態異常，需要重新創建")
                
            if need_recreate:
                self._recreate_plotter()
                
            # 根據不同模式顯示視窗
            if self.plotter:
                try:
                    if hasattr(self, '_qt_mode') and self._qt_mode:
                        # Qt 背景模式 - 應該不會阻塞
                        print("[PyVista] 顯示 Qt 背景視窗...")
                        self.plotter.show()
                        print("[PyVista] Qt 背景視窗已顯示")
                        
                    elif hasattr(self, '_standalone_mode') and self._standalone_mode:
                        # 獨立模式 - 使用最小互動
                        print("[PyVista] 顯示獨立視窗...")
                        self.plotter.show(
                            auto_close=False,
                            interactive=False
                        )
                        print("[PyVista] 獨立視窗已顯示")
                        
                    else:
                        # 離線模式或其他模式
                        print("[PyVista] 當前模式不支持視窗顯示")
                        
                except Exception as show_error:
                    print(f"[PyVista] 顯示視窗失敗: {show_error}")
                    # 嘗試使用最基本的顯示方式
                    try:
                        print("[PyVista] 嘗試基本顯示模式...")
                        self.plotter.show()
                    except Exception as basic_error:
                        print(f"[PyVista] 基本顯示也失敗: {basic_error}")
                        print("[PyVista] 建議重新初始化檢視器")
                    
        except Exception as e:
            print(f"[PyVista] 顯示獨立視窗錯誤: {e}")
            print("[PyVista] 建議重新初始化檢視器")
                
    def _recreate_plotter(self):
        """重新創建 plotter"""
        try:
            # 完全清理舊的 plotter
            if self.plotter:
                try:
                    self.plotter.close()
                except:
                    pass
                del self.plotter
                
            # 根據之前的模式重新創建 plotter
            print("[PyVista] 重新創建 plotter")
            
            if hasattr(self, '_qt_mode') and self._qt_mode:
                # 重新創建 Qt 背景模式
                try:
                    self.plotter = pvqt.BackgroundPlotter(
                        window_size=[800, 600],
                        off_screen=False,
                        show=False,
                        auto_update=True
                    )
                    print("[PyVista] Qt 背景模式重新創建成功")
                except Exception as qt_error:
                    print(f"[PyVista] Qt 模式重新創建失敗: {qt_error}")
                    # 降級到標準模式
                    self.plotter = pv.Plotter(window_size=[800, 600])
                    self._qt_mode = False
                    self._standalone_mode = True
            else:
                # 創建標準 plotter
                self.plotter = pv.Plotter(window_size=[800, 600])
                if not hasattr(self, '_standalone_mode'):
                    self._standalone_mode = True
                    
            self.plotter.set_background(self.background_color)
            
            # 添加座標軸
            self.plotter.add_axes(
                xlabel='X (m)',
                ylabel='Y (m)', 
                zlabel='Z (m)',
                line_width=3,
                labels_off=False
            )
            
            # 設定相機視角
            self.plotter.view_isometric()
            
            # 重置mesh引用
            self.current_mesh = None
            
            # 如果有保存的點雲數據，重新載入
            if self.current_point_cloud is not None:
                print("[PyVista] 重新載入點雲數據")
                self._reload_current_data()
                
            print("[PyVista] plotter 重新創建完成")
            
        except Exception as e:
            print(f"[PyVista] 重新創建 plotter 失敗: {e}")
            self.plotter = None
            
    def _reload_current_data(self):
        """重新載入當前數據到新的 plotter"""
        try:
            if self.current_point_cloud is not None:
                # 重新創建點雲數據
                if hasattr(self, '_current_distances'):
                    scalars = self._current_distances
                else:
                    scalars = self.current_point_cloud[:, 2]  # 使用 Z 座標
                    
                point_cloud = pv.PolyData(self.current_point_cloud)
                point_cloud.point_data["values"] = scalars
                
                self.current_mesh = self.plotter.add_points(
                    point_cloud,
                    scalars="values",
                    cmap=self.color_scheme,
                    point_size=self.point_size,
                    render_points_as_spheres=True
                )
                print("[PyVista] 已重新載入點雲數據")
        except Exception as e:
            print(f"[PyVista] 重新載入數據錯誤: {e}")
            
    def _is_plotter_valid(self) -> bool:
        """檢查 plotter 是否有效"""
        try:
            if not self.plotter:
                return False
                
            # 檢查渲染器是否存在且有效
            if not hasattr(self.plotter, 'ren_win') or not self.plotter.ren_win:
                return False
                
            # 檢查渲染器集合是否存在
            if not hasattr(self.plotter, 'renderers') or not self.plotter.renderers:
                return False
                
            # 檢查第一個渲染器是否有效
            renderer = self.plotter.renderers[0]
            if not hasattr(renderer, '_actors'):
                return False
                
            return True
            
        except Exception as e:
            print(f"[PyVista] 檢查 plotter 有效性時錯誤: {e}")
            return False
            
    def _safe_clear_plotter(self):
        """安全地清除 plotter 內容"""
        try:
            if self.plotter and self._is_plotter_valid():
                # 只清除點雲數據，保留座標軸等基本元素
                if self.current_mesh:
                    try:
                        self.plotter.remove_actor(self.current_mesh)
                        self.current_mesh = None
                    except:
                        # 如果單獨移除失敗，才使用完全清除
                        self.plotter.clear()
                        self._axes_added = False  # 標記需要重新添加座標軸
            else:
                print("[PyVista] plotter 無效，跳過清除操作")
        except Exception as e:
            print(f"[PyVista] 清除 plotter 時錯誤: {e}")
            # 標記需要重新創建而不是立即嘗試
            if hasattr(self, '_standalone_mode') and self._standalone_mode:
                print("[PyVista] 標記需要重新創建 plotter")
                self._needs_recreation = True
            
    def update_point_cloud(self, points: np.ndarray, colors: Optional[np.ndarray] = None, 
                          distances: Optional[np.ndarray] = None):
        """
        更新點雲顯示
        
        Args:
            points: 點雲座標陣列 shape=(N, 3) [x, y, z]
            colors: 可選的顏色陣列
            distances: 可選的距離陣列，用於顏色映射
        """
        if points is None or len(points) == 0:
            return
            
        # 檢查 plotter 狀態並重新創建如果需要
        if not self._is_plotter_valid():
            print("[PyVista] plotter 無效，重新創建...")
            if hasattr(self, '_standalone_mode') and self._standalone_mode:
                self._recreate_plotter()
            else:
                print("[PyVista] plotter 無效且不在獨立模式，跳過更新")
                return
            
        with self._update_lock:
            if self._is_updating:
                return
            self._is_updating = True
            
        try:
            # 降採樣處理大型點雲
            processed_points = self._downsample_points(points)
            
            # 準備顏色數據
            if distances is not None and len(distances) == len(processed_points):
                # 使用距離進行顏色映射
                scalars = distances[:len(processed_points)]
            elif colors is not None and len(colors) == len(processed_points):
                scalars = colors[:len(processed_points)]
            else:
                # 使用 Z 座標作為預設顏色映射
                scalars = processed_points[:, 2]
                
            # 創建 PyVista 點雲對象
            point_cloud = pv.PolyData(processed_points)
            point_cloud.point_data["values"] = scalars
            
            # 安全地清除舊的點雲，避免 OpenGL 上下文問題
            self._safe_clear_plotter()
            
            # 添加新的點雲，使用簡化的渲染設定避免 shader 錯誤
            self.current_mesh = self.plotter.add_points(
                point_cloud,
                scalars="values",
                cmap=self.color_scheme,
                point_size=self.point_size,
                render_points_as_spheres=False,  # 改為 False 減少 shader 複雜度
                opacity=1.0,
                show_scalar_bar=False  # 暫時不顯示顏色條
            )
            
            # 只在必要時重新添加座標軸
            if not hasattr(self, '_axes_added') or not self._axes_added:
                try:
                    self.plotter.add_axes(
                        xlabel='X (m)',
                        ylabel='Y (m)', 
                        zlabel='Z (m)',
                        line_width=2  # 減少線寬
                    )
                    self._axes_added = True
                except:
                    print("[PyVista] 添加座標軸失敗，跳過")
            
            # 小心地更新相機視角
            try:
                if hasattr(self.plotter, 'reset_camera'):
                    self.plotter.reset_camera()
            except:
                print("[PyVista] 相機重置失敗，跳過")
            
            self.current_point_cloud = processed_points
            
            # 保存當前的距離數據供重新載入使用
            if distances is not None and len(distances) == len(processed_points):
                self._current_distances = distances[:len(processed_points)]
            elif colors is not None and len(colors) == len(processed_points):
                self._current_distances = colors[:len(processed_points)]
            else:
                self._current_distances = processed_points[:, 2]
            
            print(f"[PyVista] 點雲已更新: {len(processed_points)} 個點")
            
        except Exception as e:
            print(f"[PyVista] 更新點雲錯誤: {e}")
            # 只在安全模式下嘗試恢復
            if hasattr(self, '_standalone_mode') and self._standalone_mode:
                print("[PyVista] 檢測到嚴重錯誤，標記需要重新初始化")
                self._needs_recreation = True
            
        finally:
            self._is_updating = False
            
    def _downsample_points(self, points: np.ndarray) -> np.ndarray:
        """
        降採樣點雲數據以提升效能
        
        Args:
            points: 原始點雲數據
            
        Returns:
            降採樣後的點雲數據
        """
        if len(points) <= self.max_display_points:
            return points
            
        # 計算降採樣因子
        downsample_factor = len(points) // self.max_display_points
        
        # 均勻降採樣
        downsampled = points[::downsample_factor]
        
        print(f"[PyVista] 降採樣: {len(points)} -> {len(downsampled)} 個點")
        return downsampled
        
    def set_point_size(self, size: float):
        """設定點雲大小"""
        self.point_size = size
        if self.current_mesh and self.plotter:
            # 更新現有點雲的大小
            self.current_mesh.GetProperty().SetPointSize(size)
            # 觸發重新渲染以立即顯示變更
            try:
                self.plotter.render()
            except Exception as e:
                print(f"[PyVista] 渲染失敗: {e}")
            
    def set_color_scheme(self, scheme: str):
        """設定顏色方案"""
        self.color_scheme = scheme
        if self.current_point_cloud is not None:
            # 重新渲染以應用新的顏色方案
            self.update_point_cloud(self.current_point_cloud)
            
    def set_background_color(self, color: str):
        """設定背景顏色"""
        self.background_color = color
        if self.plotter:
            self.plotter.set_background(color)
            
    def enable_point_picking(self, callback: Optional[Callable] = None):
        """啟用點選功能"""
        if not self.plotter:
            return
            
        self.picking_enabled = True
        self.on_point_picked = callback
        
        def pick_callback(point):
            if self.on_point_picked:
                self.on_point_picked(point)
            print(f"[PyVista] 選中點: {point}")
            
        self.plotter.enable_point_picking(callback=pick_callback)
        
    def disable_point_picking(self):
        """停用點選功能"""
        self.picking_enabled = False
        if self.plotter:
            self.plotter.disable_picking()
            
    def enable_area_selection(self, callback: Optional[Callable] = None):
        """啟用區域選取功能"""
        if not self.plotter:
            return
            
        self.on_area_selected = callback
        
        def area_callback(points):
            if self.on_area_selected:
                self.on_area_selected(points)
            print(f"[PyVista] 選中區域: {len(points)} 個點")
            
        self.plotter.enable_rectangle_picking(callback=area_callback)
        
    def take_screenshot(self, filename: Optional[str] = None) -> str:
        """擷取螢幕截圖"""
        if not self.plotter:
            return ""
            
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"pyvista_screenshot_{timestamp}.png"
            
        try:
            self.plotter.screenshot(filename)
            print(f"[PyVista] 截圖已保存: {filename}")
            return filename
        except Exception as e:
            print(f"[PyVista] 截圖失敗: {e}")
            return ""
            
    def reset_camera(self):
        """重置相機視角"""
        if self.plotter:
            self.plotter.reset_camera()
            
    def view_isometric(self):
        """設定等角視圖"""
        if self.plotter:
            self.plotter.view_isometric()
            
    def view_xy(self):
        """設定 XY 平面視圖"""
        if self.plotter:
            self.plotter.view_xy()
            
    def view_xz(self):
        """設定 XZ 平面視圖"""
        if self.plotter:
            self.plotter.view_xz()
            
    def view_yz(self):
        """設定 YZ 平面視圖"""
        if self.plotter:
            self.plotter.view_yz()
            
    def get_camera_position(self) -> tuple:
        """獲取當前相機位置"""
        if self.plotter:
            return self.plotter.camera_position
        return None
        
    def set_camera_position(self, position: tuple):
        """設定相機位置"""
        if self.plotter:
            self.plotter.camera_position = position
            
    def close(self):
        """關閉檢視器"""
        if self.plotter:
            try:
                self.plotter.close()
                self.plotter = None
                print("[PyVista] 檢視器已關閉")
            except Exception as e:
                print(f"[PyVista] 關閉檢視器錯誤: {e}")
        
        # 清除所有狀態
        self.current_point_cloud = None
        self.current_mesh = None
        self._is_updating = False
        self._axes_added = False
        if hasattr(self, '_needs_recreation'):
            self._needs_recreation = False
        
        # 清除並重新設置 UI
        self._clear_ui()
        self._setup_closed_state()
        
    def _clear_ui(self):
        """清除當前 UI 元素"""
        try:
            for widget in self.parent_frame.winfo_children():
                widget.destroy()
        except Exception as e:
            print(f"[PyVista] 清除 UI 錯誤: {e}")
            
    def _setup_closed_state(self):
        """設置關閉狀態的 UI"""
        try:
            closed_label = ttk.Label(
                self.parent_frame,
                text="PyVista 檢視器已關閉\n\n"
                     "請重新初始化檢視器以使用 3D 功能\n"
                     "點擊「初始化檢視器」按鈕重新啟動",
                justify=tk.CENTER,
                font=('Arial', 10),
                foreground="red"
            )
            closed_label.pack(fill=tk.BOTH, expand=True)
            
            print("[PyVista] 已設置關閉狀態 UI")
            
        except Exception as e:
            print(f"[PyVista] 設置關閉狀態錯誤: {e}")
            
    def is_active(self):
        """檢查檢視器是否處於活動狀態"""
        return self.plotter is not None and self._is_plotter_valid()
                
    def __del__(self):
        """析構函數"""
        self.close()


class PyVistaControlPanel:
    """PyVista 控制面板"""
    
    def __init__(self, parent_frame: tk.Frame, viewer: PyVistaViewer):
        """
        初始化控制面板
        
        Args:
            parent_frame: 父框架
            viewer: PyVista 檢視器實例
        """
        self.parent_frame = parent_frame
        self.viewer = viewer
        
        self._create_controls()
        
    def _create_controls(self):
        """創建控制元件"""
        # 點雲設定
        point_frame = ttk.LabelFrame(self.parent_frame, text="點雲設定")
        point_frame.pack(fill=tk.X, padx=5, pady=2)
        
        # 點大小控制 - 修正佈局確保數值完全可見
        size_frame = ttk.Frame(point_frame)
        size_frame.pack(fill=tk.X, padx=5, pady=2)
        
        ttk.Label(size_frame, text="點大小:").pack(side=tk.LEFT)
        
        # 數值標籤固定在右側，預留足夠空間
        self.size_label = ttk.Label(size_frame, text=f"{self.viewer.point_size:.1f}", width=5, anchor=tk.CENTER)
        self.size_label.pack(side=tk.RIGHT, padx=(5, 0))
        
        # 滑桿填滿中間空間
        self.size_var = tk.DoubleVar(value=self.viewer.point_size)
        size_scale = ttk.Scale(
            size_frame, 
            from_=0.1, 
            to=10.0, 
            variable=self.size_var,
            orient=tk.HORIZONTAL,
            command=self._on_size_change
        )
        size_scale.pack(side=tk.LEFT, padx=(5, 5), fill=tk.X, expand=True)
        
        # 顏色方案選擇
        color_frame = ttk.Frame(point_frame)
        color_frame.pack(fill=tk.X, padx=5, pady=2)
        
        ttk.Label(color_frame, text="顏色方案:").pack(side=tk.LEFT)
        
        self.color_var = tk.StringVar(value=self.viewer.color_scheme)
        color_combo = ttk.Combobox(
            color_frame,
            textvariable=self.color_var,
            values=['viridis', 'plasma', 'coolwarm', 'jet', 'rainbow'],
            state='readonly',
            width=10
        )
        color_combo.pack(side=tk.LEFT, padx=5)
        color_combo.bind('<<ComboboxSelected>>', self._on_color_change)
        
        # 視角控制
        view_frame = ttk.LabelFrame(self.parent_frame, text="視角控制")
        view_frame.pack(fill=tk.X, padx=5, pady=2)
        
        ttk.Button(view_frame, text="等角視圖", 
                  command=self.viewer.view_isometric).pack(fill=tk.X, padx=5, pady=1)
        ttk.Button(view_frame, text="XY視圖", 
                  command=self.viewer.view_xy).pack(fill=tk.X, padx=5, pady=1)
        ttk.Button(view_frame, text="XZ視圖", 
                  command=self.viewer.view_xz).pack(fill=tk.X, padx=5, pady=1)
        ttk.Button(view_frame, text="YZ視圖", 
                  command=self.viewer.view_yz).pack(fill=tk.X, padx=5, pady=1)
        
        # 功能控制 - 確保所有按鈕完全可見
        func_frame = ttk.LabelFrame(self.parent_frame, text="功能控制")
        func_frame.pack(fill=tk.X, padx=5, pady=(2, 20))
        
        ttk.Button(func_frame, text="啟用點選", 
                  command=self._toggle_picking).pack(fill=tk.X, padx=5, pady=3)
        ttk.Button(func_frame, text="重置相機", 
                  command=self.viewer.reset_camera).pack(fill=tk.X, padx=5, pady=3)
        ttk.Button(func_frame, text="截圖", 
                  command=self._take_screenshot).pack(fill=tk.X, padx=5, pady=(3, 10))
        
    def _on_size_change(self, value):
        """點大小變更回調"""
        size = float(value)
        self.size_label.config(text=f"{size:.1f}")
        self.viewer.set_point_size(size)
        
    def _on_color_change(self, event):
        """顏色方案變更回調"""
        scheme = self.color_var.get()
        self.viewer.set_color_scheme(scheme)
        
    def _toggle_picking(self):
        """切換點選功能"""
        if self.viewer.picking_enabled:
            self.viewer.disable_point_picking()
        else:
            self.viewer.enable_point_picking()
            
    def _take_screenshot(self):
        """擷取截圖"""
        filename = self.viewer.take_screenshot()
        if filename:
            messagebox.showinfo("截圖成功", f"截圖已保存:\n{filename}")
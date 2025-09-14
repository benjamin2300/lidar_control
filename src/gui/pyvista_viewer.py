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
import matplotlib.colors as mcolors

# 設置 VTK 錯誤輸出處理器，靜默處理 OpenGL 相關錯誤
try:
    import vtk
    import sys
    import io
    
    class VTKErrorHandler:
        """自定義 VTK 錯誤處理器，過濾 OpenGL 相關錯誤"""
        
        def __init__(self):
            self.original_stderr = sys.stderr
            self.error_buffer = io.StringIO()
            
        def write(self, text):
            # 檢查是否為需要忽略的錯誤
            if self._should_ignore_error(text):
                return  # 靜默忽略
            
            # 其他錯誤仍然輸出
            self.original_stderr.write(text)
        
        def flush(self):
            if hasattr(self.original_stderr, 'flush'):
                self.original_stderr.flush()
        
        def _should_ignore_error(self, text):
            """檢查是否應該忽略此錯誤"""
            if not text or not isinstance(text, str):
                return False
                
            ignore_patterns = [
                "Could not create shader object",
                "Hardware does not support the number of textures",
                "vtkShaderProgram",
                "vtkOpenGLState",
                "#version 150",
                "ERROR:root:1: #version",
                "OpenGL context"
            ]
            
            text_lower = text.lower()
            return any(pattern.lower() in text_lower for pattern in ignore_patterns)
    
    # 設置自定義錯誤處理器
    vtk_error_handler = VTKErrorHandler()
    
    # 設置 VTK 的錯誤輸出
    error_output = vtk.vtkOutputWindow()
    error_output.SetInstance(error_output)
    
except ImportError:
    print("[PyVista] 無法設置 VTK 錯誤處理器")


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

        # 為 PyVista 檢視器創建獨立的顏色映射器
        from src.data.color_mapper import DistanceColorMapper

        self.color_mapper = DistanceColorMapper()

        # 顯示設定
        self.point_size = 2.0
        self.max_display_points = 200000  # 最大顯示點數
        self.color_scheme = "viridis"  # 預設使用 viridis
        self.background_color = "white"

        # 顏色模式：'independent' 或 'sync_with_matplotlib'
        # PyVista 預設使用 matplotlib 風格的離散顏色映射
        self.color_mode = "sync_with_matplotlib"

        # 建立自定義顏色映射
        self._create_custom_colormap()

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

        # 渲染狀態標記
        self._axes_added = False
        self._scalar_bar_added = False
        self._camera_initialized = False

        self._setup_viewer()

    @staticmethod
    def _is_ignorable_opengl_error(error_msg: str) -> bool:
        """檢查是否為可忽略的 OpenGL 錯誤"""
        if not isinstance(error_msg, str):
            error_msg = str(error_msg)
        
        ignorable_patterns = [
            "Could not create shader object",
            "Hardware does not support the number of textures",
            "vtkShaderProgram",
            "OpenGL context",
            "wrapped C/C++ object",
            "has been deleted",
            "QOpenGLContext",
            "makeCurrent",
            "Invalid drawable",
            "OpenGL version"
        ]
        
        error_lower = error_msg.lower()
        return any(pattern.lower() in error_lower for pattern in ignorable_patterns)
    
    def _safe_execute(self, operation_name: str, operation):
        """安全執行操作，忽略 OpenGL 相關錯誤"""
        try:
            return operation()
        except Exception as e:
            if self._is_ignorable_opengl_error(str(e)):
                print(f"[PyVista] {operation_name} - 忽略 OpenGL 錯誤: {e}")
                return None
            else:
                print(f"[PyVista] {operation_name} - 非 OpenGL 錯誤: {e}")
                raise

    def _create_custom_colormap(self):
        """基於 DistanceColorMapper 創建 PyVista 相容的顏色映射（修復顏色顯示）"""
        if not self.color_mapper:
            return

        # 獲取 matplotlib 的顏色列表
        colors = self.color_mapper.colors
        print(f"[PyVista] 創建顏色映射，顏色數: {len(colors)}, 顏色: {colors}")

        # 將 matplotlib 顏色名稱轉換為 RGB 值
        rgb_colors = []
        for i, color_name in enumerate(colors):
            try:
                rgb = mcolors.to_rgb(color_name)
                rgb_colors.append(rgb)
                print(f"[PyVista] 顏色 {i}: {color_name} -> {rgb}")
            except Exception as e:
                print(f"[PyVista] 轉換顏色失敗 {color_name}: {e}")
                rgb_colors.append((1.0, 0.0, 0.0))  # 預設紅色

        # 使用 matplotlib 的 ListedColormap 來創建 PyVista 相容的顏色映射
        from matplotlib.colors import ListedColormap

        self.pv_colormap = ListedColormap(rgb_colors, name="distance_colormap")

        print(f"[PyVista] 顏色映射已創建，顏色數: {len(rgb_colors)}")

    def _map_distances_to_color_indices(self, distances: np.ndarray) -> np.ndarray:
        """將距離映射到離散的顏色索引（修復顏色顯示問題）"""
        if not self.color_mapper:
            # 如果沒有 color_mapper，回退到連續映射
            return distances

        try:
            # 使用 color_mapper 的邏輯將距離映射到顏色索引
            color_indices = self.color_mapper.map_distances_to_colors(distances)

            # Debug: 輸出顏色映射結果
            if len(color_indices) > 0:
                unique_colors = np.unique(color_indices)
                print(
                    f"[PyVista 顏色映射] 距離範圍: [{np.min(distances):.2f}, {np.max(distances):.2f}]"
                )
                print(f"[PyVista 顏色映射] 使用的顏色索引: {unique_colors}")
                print(f"[PyVista 顏色映射] 可用顏色數: {len(self.color_mapper.colors)}")

            # 確保索引在有效範圍內
            color_indices = np.clip(color_indices, 0, len(self.color_mapper.colors) - 1)

            return color_indices.astype(float)  # PyVista 需要 float 類型

        except Exception as e:
            print(f"[PyVista] 顏色映射錯誤: {e}")
            # 回退到連續映射
            return distances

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
                    os.environ.setdefault("QT_QPA_PLATFORM", "windows")

                    # 使用 BackgroundPlotter 避免 OpenGL 上下文問題
                    # 修復：使用 tuple 而不是 list
                    self.plotter = pvqt.BackgroundPlotter(
                        window_size=(800, 600),  # 改為 tuple
                        off_screen=False,
                        show=False,
                        auto_update=True,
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
                            window_size=(800, 600), off_screen=False  # 改為 tuple
                        )
                        self._offline_mode = False
                        self._standalone_mode = True
                        self._qt_mode = False
                    except Exception as standalone_error:
                        print(f"[PyVista] 獨立模式也失敗: {standalone_error}")
                        print("[PyVista] 使用離線模式...")
                        self.plotter = pv.Plotter(
                            off_screen=True, window_size=(800, 600)  # 改為 tuple
                        )
                        self._offline_mode = True
                        self._qt_mode = False
            else:
                print("[PyVista] 使用可見模式 (啟用持續更新)")
                self.plotter = pv.Plotter(off_screen=False, window_size=(800, 600))
                self._offline_mode = False

            # 設定背景和主題
            self.plotter.set_background(self.background_color)

            # 不在這裡添加坐標軸，留給 update_point_cloud 處理
            # 這樣可以避免重複添加和位置衝突問題

            # 設定相機視角
            self.plotter.view_isometric()

            # 嵌入到 Tkinter 框架
            if self._offline_mode:
                self._setup_offline_placeholder()
            elif hasattr(self, "_standalone_mode") and self._standalone_mode:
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
            if hasattr(self.plotter, "app_window"):
                # 主要訊息
                placeholder_label = ttk.Label(
                    self.parent_frame,
                    text="PyVista 3D 檢視器\n(Qt 背景模式)",
                    justify=tk.CENTER,
                    font=("Arial", 12),
                )
                placeholder_label.pack(fill=tk.X, pady=20)

                # 添加控制按鈕
                button_frame = ttk.Frame(self.parent_frame)
                button_frame.pack(fill=tk.X, padx=20, pady=10)

                ttk.Button(
                    button_frame, 
                    text="顯示 3D 視窗", 
                    command=self._show_standalone_window
                ).pack(fill=tk.X, pady=2)

                print("[PyVista] Qt 模式已準備好，請手動開啟 3D 視窗")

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
                font=("Arial", 8),
                foreground="orange",
            )
            placeholder_label.pack(fill=tk.X, pady=5)

            # 添加截圖按鈕
            screenshot_btn = ttk.Button(
                self.parent_frame, text="生成截圖", command=self._offline_screenshot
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
            # 主要訊息
            placeholder_label = ttk.Label(
                self.parent_frame,
                text="PyVista 3D 檢視器 (獨立視窗模式)\n載入數據後點擊下方按鈕開啟 3D 視窗",
                justify=tk.CENTER,
                font=("Arial", 9),
                foreground="blue",
            )
            placeholder_label.pack(fill=tk.X, pady=20)

            # 狀態顯示
            status_label = ttk.Label(
                self.parent_frame,
                text="✓ PyVista 檢視器已準備就緒",
                justify=tk.CENTER,
                font=("Arial", 8),
                foreground="green",
            )
            status_label.pack(pady=5)

            # 恢復左側的控制按鈕 - 垂直排列
            button_frame = ttk.Frame(self.parent_frame)
            button_frame.pack(fill=tk.X, padx=20, pady=20)

            # 主要按鈕：顯示 3D 視窗
            show_3d_btn = ttk.Button(
                button_frame, 
                text="顯示 3D 視窗", 
                command=self._show_standalone_window
            )
            show_3d_btn.pack(fill=tk.X, pady=5)

            # 次要按鈕：生成截圖
            screenshot_btn = ttk.Button(
                button_frame, 
                text="生成截圖", 
                command=self._offline_screenshot
            )
            screenshot_btn.pack(fill=tk.X, pady=2)

        except Exception as e:
            print(f"[PyVista] 獨立模式設置錯誤: {e}")

    def _show_standalone_window(self):
        """顯示 PyVista 視窗 - 修復版本，只顯示主視窗"""
        try:
            print("[PyVista] 啟動 3D 檢視器...")
            
            # 檢查是否有數據
            if self.current_point_cloud is None:
                print("[PyVista] 沒有點雲數據，請先載入測試數據")
                messagebox.showinfo("提示", "請先切換到測試模式並生成測試數據，\n或連接 LiDAR 設備獲取實際數據")
                return
            
            # 檢查主 plotter 是否有效
            if not self._is_plotter_valid():
                print("[PyVista] 主 plotter 無效，重新創建...")
                self._recreate_plotter()
            
            print(f"[PyVista] Plotter 類型: {type(self.plotter)}")
            
            # 根據 plotter 類型採取不同策略
            if 'BackgroundPlotter' in str(type(self.plotter)):
                # BackgroundPlotter 策略
                print("[PyVista] 檢測到 BackgroundPlotter，使用背景模式...")
                
                try:
                    # 確保視窗可見
                    if hasattr(self.plotter, 'app_window'):
                        if hasattr(self.plotter.app_window, 'show'):
                            self.plotter.app_window.show()
                            self.plotter.app_window.raise_()
                            self.plotter.app_window.activateWindow()
                            print("[PyVista] BackgroundPlotter 視窗已顯示")
                        else:
                            print("[PyVista] BackgroundPlotter 沒有 app_window.show 方法")
                    
                    # 確保有數據顯示
                    if self.current_mesh is None:
                        print("[PyVista] 重新載入數據到 BackgroundPlotter...")
                        self._reload_current_data()
                    
                    # 強制更新和渲染
                    if hasattr(self.plotter, 'update'):
                        self.plotter.update()
                    
                    print(f"[PyVista] BackgroundPlotter 顯示 {len(self.current_point_cloud)} 個點")
                    
                except Exception as bg_error:
                    print(f"[PyVista] BackgroundPlotter 顯示失敗: {bg_error}")
                    
            else:
                # 標準 Plotter 策略
                print("[PyVista] 檢測到標準 Plotter，使用標準模式...")
                
                try:
                    # 確保有數據顯示
                    if self.current_mesh is None:
                        print("[PyVista] 重新載入數據到標準 Plotter...")
                        self._reload_current_data()
                    
                    # 顯示視窗
                    if hasattr(self.plotter, 'show'):
                        self.plotter.show(interactive=True, auto_close=False)
                        print("[PyVista] 標準 Plotter 視窗已顯示")
                    else:
                        print("[PyVista] 標準 Plotter 沒有 show 方法")
                        
                except Exception as std_error:
                    print(f"[PyVista] 標準 Plotter 顯示失敗: {std_error}")
            
        except Exception as e:
            print(f"[PyVista] 顯示視窗失敗: {e}")
            messagebox.showerror("PyVista 錯誤", f"無法顯示 3D 視窗:\n{e}\n\n請檢查 PyVista 和 Qt 安裝")



    def _fallback_to_standard_plotter(self):
        """降級到標準 Plotter"""
        try:
            print("[PyVista] 正在創建標準 Plotter 作為備用...")
            
            # 關閉現有 plotter
            if self.plotter:
                try:
                    self.plotter.close()
                except:
                    pass
            
            # 創建標準 Plotter
            import pyvista as pv
            self.plotter = pv.Plotter(window_size=(800, 600))
            self.plotter.set_background(self.background_color)
            
            # 重新載入數據
            if self.current_point_cloud is not None:
                self._reload_current_data()
            
            # 顯示視窗
            self.plotter.show(auto_close=False, interactive=True)
            print("[PyVista] 標準 Plotter 顯示成功")
            
        except Exception as e:
            print(f"[PyVista] 標準 Plotter 備用方案失敗: {e}")

    def _emergency_plotter_fallback(self):
        """緊急備用方案 - 創建最簡單的 Plotter"""
        try:
            print("[PyVista] 執行緊急備用方案...")
            
            import pyvista as pv
            import numpy as np
            
            # 創建最簡單的測試視窗
            plotter = pv.Plotter()
            plotter.set_background("white")
            
            # 添加一個簡單的測試物件
            sphere = pv.Sphere()
            plotter.add_mesh(sphere, color="red", opacity=0.5)
            plotter.add_text("PyVista 測試視窗", font_size=12)
            
            # 顯示
            plotter.show()
            print("[PyVista] 緊急備用視窗已顯示")
            
        except Exception as e:
            print(f"[PyVista] 緊急備用方案也失敗: {e}")
            print("[PyVista] 建議檢查 PyVista 和 VTK 安裝")

    def _recreate_plotter(self):
        """重新創建 plotter"""
        try:
            # 保存相機狀態（如果已經初始化過）
            saved_camera_position = None
            was_camera_initialized = hasattr(self, "_camera_initialized") and self._camera_initialized
            
            if was_camera_initialized and self.plotter and hasattr(self.plotter, "camera_position"):
                try:
                    saved_camera_position = self.plotter.camera_position
                    print(f"[PyVista] 保存相機狀態用於重新創建: {type(saved_camera_position)}")
                except Exception as e:
                    print(f"[PyVista] 無法保存相機狀態: {e}")
            
            # 完全清理舊的 plotter
            if self.plotter:
                try:
                    self.plotter.close()
                except:
                    pass
                del self.plotter

            # 根據之前的模式重新創建 plotter
            print("[PyVista] 重新創建 plotter")

            if hasattr(self, "_qt_mode") and self._qt_mode:
                # 重新創建 Qt 背景模式
                try:
                    self.plotter = pvqt.BackgroundPlotter(
                        window_size=[800, 600],
                        off_screen=False,
                        show=False,
                        auto_update=True,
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
                if not hasattr(self, "_standalone_mode"):
                    self._standalone_mode = True

            self.plotter.set_background(self.background_color)

            # 不在這裡添加坐標軸，留給 update_point_cloud 處理
            # 避免重複添加和位置衝突

            # 恢復相機狀態或使用預設視角
            if was_camera_initialized and saved_camera_position is not None:
                try:
                    self.plotter.camera_position = saved_camera_position
                    self._camera_initialized = True  # 保持已初始化狀態
                    print("[PyVista] 已恢復相機狀態")
                except Exception as e:
                    print(f"[PyVista] 恢復相機狀態失敗: {e}")
                    # 如果恢復失敗，使用預設視角但保持初始化狀態
                    self.plotter.view_isometric()
                    self._camera_initialized = True
            else:
                # 設定預設相機視角
                self.plotter.view_isometric()
                self._camera_initialized = False  # 等待首次初始化

            # 重置mesh引用和渲染狀態標記
            self.current_mesh = None
            self._axes_added = False
            self._scalar_bar_added = False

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
                if hasattr(self, "_current_distances"):
                    raw_distances = self._current_distances
                    # 只有在同步模式下才轉換為離散顏色索引
                    if self.color_mode == "sync_with_matplotlib" and self.color_mapper:
                        scalars = self._map_distances_to_color_indices(raw_distances)
                    else:
                        scalars = raw_distances
                else:
                    scalars = self.current_point_cloud[:, 2]  # 使用 Z 座標

                point_cloud = pv.PolyData(self.current_point_cloud)
                point_cloud.point_data["values"] = scalars

                # 根據顏色模式選擇渲染方式
                if (
                    self.color_mode == "sync_with_matplotlib"
                    and self.color_mapper
                    and hasattr(self, "pv_colormap")
                ):
                    # 同步模式：使用 matplotlib 的離散顏色映射
                    self.current_mesh = self.plotter.add_points(
                        point_cloud,
                        scalars="values",
                        cmap=self.pv_colormap,
                        point_size=self.point_size,
                        render_points_as_spheres=False,
                    )
                else:
                    # 獨立模式：使用標準的連續顏色映射
                    self.current_mesh = self.plotter.add_points(
                        point_cloud,
                        scalars="values",
                        cmap=self.color_scheme,
                        point_size=self.point_size,
                        render_points_as_spheres=False,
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
            if not hasattr(self.plotter, "ren_win") or not self.plotter.ren_win:
                return False

            # 檢查渲染器集合是否存在
            if not hasattr(self.plotter, "renderers") or not self.plotter.renderers:
                return False

            # 檢查第一個渲染器是否有效
            renderer = self.plotter.renderers[0]
            if not hasattr(renderer, "_actors"):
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
                        self._scalar_bar_added = False  # 標記需要重新添加標量條
                        # 注意：不重置 _camera_initialized，保持用戶的相機設定
            else:
                print("[PyVista] plotter 無效，跳過清除操作")
        except Exception as e:
            print(f"[PyVista] 清除 plotter 時錯誤: {e}")
            # 標記需要重新創建而不是立即嘗試
            if hasattr(self, "_standalone_mode") and self._standalone_mode:
                print("[PyVista] 標記需要重新創建 plotter")
                self._needs_recreation = True

    def update_point_cloud(
        self,
        points: np.ndarray,
        colors: Optional[np.ndarray] = None,
        distances: Optional[np.ndarray] = None,
    ):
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
            if hasattr(self, "_standalone_mode") and self._standalone_mode:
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
            
            # 座標修正已在data_processor中處理，此處不再需要額外修改
            # if len(processed_points) > 0:
            #     processed_points = processed_points.copy()  # 避免修改原始數據
            #     processed_points[:, 0] = -processed_points[:, 0]  # X座標取反

            # 準備顏色數據
            if distances is not None and len(distances) == len(processed_points):
                raw_distances = distances[: len(processed_points)]
                scalars = raw_distances
                use_gradient_mode = self.color_mapper and self.color_mapper.gradient_mode
            elif colors is not None and len(colors) == len(processed_points):
                scalars = colors[: len(processed_points)]
                use_gradient_mode = False
            else:
                scalars = processed_points[:, 2]
                use_gradient_mode = False

            # 創建 PyVista 點雲對象
            point_cloud = pv.PolyData(processed_points)
            point_cloud.point_data["values"] = scalars

            # 安全地清除舊的點雲，避免 OpenGL 上下文問題
            self._safe_clear_plotter()

            # 配置 scalar bar 位置和大小，避免與坐標軸重疊，並根據數據範圍調整
            show_scalar_bar = (
                not hasattr(self, "_scalar_bar_added") or not self._scalar_bar_added
            )

            # 計算合適的標籤數量和格式
            scalar_min = np.min(scalars)
            scalar_max = np.max(scalars)

            # 在漸變模式下使用智能刻度
            if use_gradient_mode and self.color_mapper:
                max_distance = scalar_max * 1.1
                smart_ticks = self.color_mapper.generate_smart_ticks(max_distance)
                n_labels = len(smart_ticks)

                # 根據距離範圍選擇格式
                if max_distance > 100:
                    fmt = "%.0f"
                else:
                    fmt = "%.1f"
            else:
                # 原有邏輯
                scalar_range_val = scalar_max - scalar_min
                if scalar_range_val > 1000:
                    n_labels = 4  # 大範圍用較少標籤
                    fmt = "%.0f"  # 整數顯示
                elif scalar_range_val > 100:
                    n_labels = 5
                    fmt = "%.0f"
                elif scalar_range_val > 10:
                    n_labels = 6
                    fmt = "%.1f"
                else:
                    n_labels = 6
                    fmt = "%.2f"

            # 配置 scalar bar 參數
            scalar_bar_args = (
                {
                    "title": "距離 (m)",
                    "n_labels": n_labels,
                    "fmt": fmt,
                    "position_x": 0.82,
                    "position_y": 0.15,
                    "width": 0.15,
                    "height": 0.5,
                    "label_font_size": 9,
                    "title_font_size": 11,
                    "color": "black",
                    "font_family": "arial",
                    "vertical": True
                }
                if show_scalar_bar
                else None
            )

            point_cloud.set_active_scalars("values")

            if use_gradient_mode:
                # 漸變模式：使用連續顏色映射
                selected_cmap = self.color_mapper.get_colormap()
                cmap_name = selected_cmap.name if hasattr(selected_cmap, 'name') else self.color_mapper.gradient_colormap

                # 使用動態範圍
                max_distance = scalar_max * 1.1
                scalar_range = [0, max_distance]

                self.current_mesh = self.plotter.add_points(
                    point_cloud,
                    scalars="values",
                    cmap=cmap_name,
                    point_size=self.point_size,
                    render_points_as_spheres=False,
                    opacity=1.0,
                    show_scalar_bar=show_scalar_bar,
                    scalar_bar_args=scalar_bar_args,
                    clim=scalar_range,
                )

                print(f"[PyVista] 漸變模式渲染，距離範圍: [0, {max_distance:.1f}]")
            elif (
                self.color_mode == "sync_with_matplotlib"
                and self.color_mapper
                and not use_gradient_mode
                and hasattr(self, "pv_colormap")
            ):
                # 離散模式：使用自定義離散顏色映射
                scalar_range = [scalar_min, scalar_max]

                self.current_mesh = self.plotter.add_points(
                    point_cloud,
                    scalars="values",
                    cmap=self.pv_colormap,
                    point_size=self.point_size,
                    render_points_as_spheres=False,
                    opacity=1.0,
                    show_scalar_bar=show_scalar_bar,
                    scalar_bar_args=scalar_bar_args,
                    clim=scalar_range,
                )

                print(f"[PyVista] 離散模式渲染，距離範圍: [{scalar_min:.2f}, {scalar_max:.2f}]")
            else:
                # 標準模式：使用預設連續顏色映射
                self.current_mesh = self.plotter.add_points(
                    point_cloud,
                    scalars="values",
                    cmap=self.color_scheme,
                    point_size=self.point_size,
                    render_points_as_spheres=False,
                    opacity=1.0,
                    show_scalar_bar=show_scalar_bar,
                    scalar_bar_args=scalar_bar_args,
                )

                print(f"[PyVista] 標準模式渲染，使用 {self.color_scheme} colormap")

            # 標記標量條已添加
            if show_scalar_bar:
                self._scalar_bar_added = True

            # 添加坐標軸，使用更明顯的設置
            if not hasattr(self, "_axes_added") or not self._axes_added:
                try:
                    # 方法1: 嘗試添加角落的坐標軸指示器
                    self.plotter.add_axes(
                        xlabel="X",
                        ylabel="Y", 
                        zlabel="Z",
                        line_width=4,
                        cone_radius=0.4,
                        shaft_length=0.8,
                        tip_length=0.2,
                        label_size=(0.05, 0.05),
                        x_color="red",
                        y_color="green",
                        z_color="blue"
                    )
                    self._axes_added = True
                    print("[PyVista] 角落坐標軸已添加")
                except Exception as e:
                    print(f"[PyVista] 角落坐標軸失敗: {e}")
                    # 方法2: 嘗試原點坐標軸
                    try:
                        # 計算合適的坐標軸長度
                        if len(processed_points) > 0:
                            point_range = np.max(processed_points, axis=0) - np.min(processed_points, axis=0)
                            axis_length = np.max(point_range) * 0.3  # 軸長度為數據範圍的30%
                        else:
                            axis_length = 1.0
                        
                        # 添加原點坐標軸
                        axes = pv.Axes(show_actor=True, actor_scale=axis_length, line_width=5)
                        self.plotter.add_mesh(axes, color="black")
                        
                        self._axes_added = True
                        print(f"[PyVista] 原點坐標軸已添加，長度: {axis_length:.2f}")
                    except Exception as e2:
                        print(f"[PyVista] 原點坐標軸也失敗: {e2}")
                        # 方法3: 最簡單的坐標軸
                        try:
                            self.plotter.show_axes()
                            self._axes_added = True
                            print("[PyVista] 簡單坐標軸已添加")
                        except:
                            print("[PyVista] 所有坐標軸方法都失敗，跳過")

            # 只在第一次設置相機視角，後續保持用戶視角
            if not hasattr(self, "_camera_initialized") or not self._camera_initialized:
                try:
                    if hasattr(self.plotter, "reset_camera"):
                        self.plotter.reset_camera()

                        # 檢查數據範圍並調整視角
                        if len(processed_points) > 0:
                            x_min, x_max = np.min(processed_points[:, 0]), np.max(processed_points[:, 0])
                            y_min, y_max = np.min(processed_points[:, 1]), np.max(processed_points[:, 1])
                            z_min, z_max = np.min(processed_points[:, 2]), np.max(processed_points[:, 2])

                            print(f"[PyVista] 初始數據範圍: X=[{x_min:.2f}, {x_max:.2f}], Y=[{y_min:.2f}, {y_max:.2f}], Z=[{z_min:.2f}, {z_max:.2f}]")

                            # 設置等距投影視角（僅第一次）
                            self.plotter.camera_position = "isometric"
                            self.plotter.camera.zoom(0.8)
                            self._camera_initialized = True
                            print("[PyVista] 相機視角已初始化，後續更新將保持用戶視角")

                except Exception as e:
                    print(f"[PyVista] 相機初始化失敗: {e}")
            else:
                # 後續更新不重置相機，保持動畫流暢
                print("[PyVista] 保持用戶相機視角，繼續更新動畫")

            self.current_point_cloud = processed_points

            # 保存當前的距離數據供重新載入使用
            if distances is not None and len(distances) == len(processed_points):
                self._current_distances = distances[: len(processed_points)]
            elif colors is not None and len(colors) == len(processed_points):
                self._current_distances = colors[: len(processed_points)]
            else:
                self._current_distances = processed_points[:, 2]

            # 輸出更詳細的點雲訊息
            if len(processed_points) > 0:
                print(f"[PyVista] 點雲已更新: {len(processed_points)} 個點")
                print(f"[PyVista] Scalar 範圍: [{scalar_min:.2f}, {scalar_max:.2f}], 使用 {n_labels} 個標籤，格式: {fmt}")

            # 觸發渲染更新
            if self.plotter and self._is_plotter_valid():
                try:
                    self.plotter.render()
                    print(f"[PyVista] 渲染更新完成: {len(processed_points)} 個點")
                except Exception as render_error:
                    print(f"[PyVista] 渲染更新失敗: {render_error}")

        except Exception as e:
            print(f"[PyVista] 更新點雲錯誤: {e}")
            if hasattr(self, "_standalone_mode") and self._standalone_mode:
                print("[PyVista] 檢測到錯誤，標記需要重新初始化")
                self._needs_recreation = True
                # 注意：保留相機狀態，除非是 plotter 完全無效的嚴重錯誤
                if not self._is_plotter_valid():
                    print("[PyVista] plotter 完全無效，將重置相機狀態")
                    if hasattr(self, "_camera_initialized"):
                        delattr(self, "_camera_initialized")

        finally:
            self._is_updating = False

    def _downsample_points(self, points: np.ndarray) -> np.ndarray:
        """
        原本的降採樣功能已停用，直接返回原始點雲數據
        
        Args:
            points: 原始點雲數據

        Returns:
            完整的原始點雲數據
        """
        print(f"[PyVista] 顯示完整點雲: {len(points)} 個點")
        return points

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
        """設定顏色方案（僅在獨立模式下有效）"""
        if self.color_mode == "independent":
            self.color_scheme = scheme
            if self.current_point_cloud is not None:
                # 重新渲染以應用新的顏色方案
                self.update_point_cloud(self.current_point_cloud)

    def set_color_mode(self, mode: str):
        """設定顏色模式"""
        if mode not in ["independent", "sync_with_matplotlib"]:
            raise ValueError("顏色模式必須是 'independent' 或 'sync_with_matplotlib'")

        self.color_mode = mode

        # 如果有當前數據，重新渲染
        if self.current_point_cloud is not None and hasattr(self, "_current_distances"):
            self.update_point_cloud(
                self.current_point_cloud, distances=self._current_distances
            )

    def update_color_mapper(self, color_mapper=None):
        """更新顏色映射器並重新創建顏色映射"""
        if color_mapper:
            self.color_mapper = color_mapper
            self._create_custom_colormap()

            # 如果當前是同步模式且有數據，重新渲染
            if (
                self.color_mode == "sync_with_matplotlib"
                and self.current_point_cloud is not None
                and hasattr(self, "_current_distances")
            ):
                self.update_point_cloud(
                    self.current_point_cloud, distances=self._current_distances
                )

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

    def _cleanup_qt_resources(self):
        """專門處理 Qt BackgroundPlotter 的資源清理"""
        if not (hasattr(self, '_qt_mode') and self._qt_mode):
            return
        
        try:
            import gc
            
            # 1. 確保停止所有 Qt 相關的渲染
            if hasattr(self.plotter, 'update'):
                try:
                    # 停止自動更新
                    if hasattr(self.plotter, 'auto_update'):
                        self.plotter.auto_update = False
                except:
                    pass
            
            # 2. 處理 Qt 事件循環
            try:
                import PyQt5.QtCore as QtCore
                app = QtCore.QCoreApplication.instance()
                if app:
                    app.processEvents()  # 處理待處理的事件
            except:
                pass
            
            # 3. 關閉 plotter（在 Qt 上下文中）
            if hasattr(self.plotter, 'close'):
                try:
                    self.plotter.close()
                except RuntimeError as e:
                    # 忽略 Qt 對象已刪除的錯誤
                    if "wrapped C/C++ object" in str(e) or "has been deleted" in str(e):
                        print(f"[PyVista] Qt 對象已清理: {e}")
                    else:
                        raise
            
            # 4. 強制垃圾回收釋放 Qt 資源
            gc.collect()
            
            print("[PyVista] Qt 資源清理完成")
            
        except Exception as e:
            print(f"[PyVista] Qt 資源清理時忽略錯誤: {e}")

    def close(self):
        """關閉檢視器，確保資源正確釋放"""
        if not self.plotter:
            return
        
        try:
            print("[PyVista] 開始關閉檢視器...")
            
            # 1. 停止所有更新操作
            self._is_updating = True  # 防止新的更新
            
            # 2. 清除場景中的所有內容（在 OpenGL 上下文有效時）
            try:
                if hasattr(self.plotter, 'clear'):
                    self.plotter.clear()
                elif hasattr(self.plotter, 'remove_actor'):
                    # 清除所有 actors
                    for actor in self.plotter.renderer.GetActors():
                        self.plotter.remove_actor(actor)
            except Exception as clear_error:
                print(f"[PyVista] 清除場景時忽略錯誤: {clear_error}")
            
            # 3. 使用專門的 Qt 清理方法
            if hasattr(self, '_qt_mode') and self._qt_mode:
                self._cleanup_qt_resources()
            else:
                # 4. 標準 plotter 關閉
                try:
                    if hasattr(self.plotter, 'close'):
                        self.plotter.close()
                except Exception as close_error:
                    print(f"[PyVista] 標準關閉時忽略錯誤: {close_error}")
            
            print("[PyVista] 檢視器已關閉")
            
        except Exception as e:
            # 靜默處理所有關閉時的錯誤，特別是 OpenGL 相關錯誤
            print(f"[PyVista] 關閉時發生錯誤（已忽略）: {e}")
        
        finally:
            # 5. 確保狀態重置（無論是否有錯誤）
            self.plotter = None
            self.current_point_cloud = None
            self.current_mesh = None
            self._is_updating = False
            self._axes_added = False
            self._scalar_bar_added = False
            self._camera_initialized = False
            
            if hasattr(self, "_needs_recreation"):
                self._needs_recreation = False
            
            # 6. 清除並重新設置 UI
            try:
                self._clear_ui()
                self._setup_closed_state()
            except:
                pass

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
                text="PyVista 檢視器已關閉\n\n" "請重新初始化檢視器以使用 3D 功能\n" "點擊「初始化檢視器」按鈕重新啟動",
                justify=tk.CENTER,
                font=("Arial", 10),
                foreground="red",
            )
            closed_label.pack(fill=tk.BOTH, expand=True)

            print("[PyVista] 已設置關閉狀態 UI")

        except Exception as e:
            print(f"[PyVista] 設置關閉狀態錯誤: {e}")

    def is_active(self):
        """檢查檢視器是否處於活動狀態"""
        return self.plotter is not None and self._is_plotter_valid()

    # 析構函數已移除，避免垃圾回收時的 OpenGL 上下文問題
    # 請顯式調用 close() 方法來釋放資源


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
        self.size_label = ttk.Label(
            size_frame, text=f"{self.viewer.point_size:.1f}", width=5, anchor=tk.CENTER
        )
        self.size_label.pack(side=tk.RIGHT, padx=(5, 0))

        # 滑桿填滿中間空間
        self.size_var = tk.DoubleVar(value=self.viewer.point_size)
        size_scale = ttk.Scale(
            size_frame,
            from_=0.1,
            to=10.0,
            variable=self.size_var,
            orient=tk.HORIZONTAL,
            command=self._on_size_change,
        )
        size_scale.pack(side=tk.LEFT, padx=(5, 5), fill=tk.X, expand=True)

        # 複製 matplotlib 的顏色映射設定介面
        # 分隔線
        separator = ttk.Separator(point_frame, orient="horizontal")
        separator.pack(fill=tk.X, padx=5, pady=10)

        # 距離顏色對照顯示
        self._create_color_legend_display(point_frame)

        # 顏色映射設定按鈕
        color_settings_frame = ttk.LabelFrame(point_frame, text="顏色映射設定")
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

        # 視角控制
        view_frame = ttk.LabelFrame(self.parent_frame, text="視角控制")
        view_frame.pack(fill=tk.X, padx=5, pady=2)

        ttk.Button(view_frame, text="等角視圖", command=self.viewer.view_isometric).pack(
            fill=tk.X, padx=5, pady=1
        )
        ttk.Button(view_frame, text="XY視圖", command=self.viewer.view_xy).pack(
            fill=tk.X, padx=5, pady=1
        )
        ttk.Button(view_frame, text="XZ視圖", command=self.viewer.view_xz).pack(
            fill=tk.X, padx=5, pady=1
        )
        ttk.Button(view_frame, text="YZ視圖", command=self.viewer.view_yz).pack(
            fill=tk.X, padx=5, pady=1
        )

        # PyVista 顯示控制
        display_frame = ttk.LabelFrame(self.parent_frame, text="3D 顯示控制")
        display_frame.pack(fill=tk.X, padx=5, pady=2)

        # 顯示帶有 MenuBar 的 3D 視窗按鈕
        ttk.Button(
            display_frame, 
            text="顯示 3D 視窗 (含選單列)", 
            command=self._show_3d_window
        ).pack(fill=tk.X, padx=5, pady=2)
        
        # 額外的截圖按鈕 (離線模式也可用)
        if hasattr(self.viewer, '_offline_mode') and self.viewer._offline_mode:
            ttk.Button(
                display_frame, 
                text="生成離線截圖", 
                command=self.viewer._offline_screenshot
            ).pack(fill=tk.X, padx=5, pady=2)

        # 功能控制 - 確保所有按鈕完全可見
        func_frame = ttk.LabelFrame(self.parent_frame, text="功能控制")
        func_frame.pack(fill=tk.X, padx=5, pady=(2, 20))

        ttk.Button(func_frame, text="啟用點選", command=self._toggle_picking).pack(
            fill=tk.X, padx=5, pady=3
        )
        ttk.Button(func_frame, text="重置相機", command=self.viewer.reset_camera).pack(
            fill=tk.X, padx=5, pady=3
        )
        ttk.Button(func_frame, text="截圖", command=self._take_screenshot).pack(
            fill=tk.X, padx=5, pady=(3, 10)
        )

    def _on_size_change(self, value):
        """點大小變更回調"""
        size = float(value)
        self.size_label.config(text=f"{size:.1f}")
        self.viewer.set_point_size(size)

    def _create_color_legend_display(self, parent_frame):
        """創建顏色對照圖例顯示"""
        # 圖例說明
        info_label = ttk.Label(
            parent_frame, text="動態距離顏色對照表", font=("Arial", 10, "bold")
        )
        info_label.pack(pady=5)

        # 當前比例尺狀態
        current_max = self.viewer.color_mapper.current_max_distance
        self.scale_info_label = ttk.Label(
            parent_frame,
            text=f"當前比例尺: {current_max:.0f}米",
            font=("Arial", 8),
            foreground="blue",
        )
        self.scale_info_label.pack(pady=2)

        # 創建可滾動的顏色映射區域
        self.legend_frame = ttk.Frame(parent_frame)
        self.legend_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 初始創建顏色映射
        self._update_color_legend_display()

        # 分隔線
        separator = ttk.Separator(parent_frame, orient="horizontal")
        separator.pack(fill=tk.X, padx=5, pady=10)

    def _update_color_legend_display(self):
        """更新顏色圖例顯示"""
        # 檢查 legend_frame 是否存在
        if not hasattr(self, "legend_frame"):
            return

        # 清除舊的顯示
        for widget in self.legend_frame.winfo_children():
            widget.destroy()

        # 更新比例尺信息
        if hasattr(self, "scale_info_label"):
            current_max = self.viewer.color_mapper.current_max_distance
            self.scale_info_label.config(text=f"當前比例尺: {current_max:.0f}米")

        # 獲取顏色映射信息
        legend_info = self.viewer.color_mapper.get_legend_info()

        # 創建顏色方塊和標籤
        for range_text, color in legend_info:
            range_frame = ttk.Frame(self.legend_frame)
            range_frame.pack(fill=tk.X, pady=1)

            # 顏色方塊 (使用Canvas繪製)
            color_canvas = tk.Canvas(
                range_frame, width=18, height=18, highlightthickness=0
            )
            color_canvas.pack(side=tk.LEFT, padx=(0, 5))

            # 轉換顏色名稱為實際顏色
            try:
                # 創建一個小的顏色方塊
                color_canvas.create_rectangle(0, 0, 18, 18, fill=color, outline="black")
            except tk.TclError:
                # 如果顏色名稱無效，使用灰色
                color_canvas.create_rectangle(
                    0, 0, 18, 18, fill="gray", outline="black"
                )

            # 範圍標籤
            range_label = ttk.Label(range_frame, text=range_text, font=("Arial", 8))
            range_label.pack(side=tk.LEFT)

    def _show_color_mapping_settings(self):
        """顯示顏色映射設定對話框"""
        self.viewer.color_mapper.show_color_mapping_dialog(self.parent_frame)
        # 更新 PyVista 檢視器的顏色映射
        self.viewer.update_color_mapper(self.viewer.color_mapper)
        # 更新顏色對照顯示
        self._update_color_legend_display()

    def _show_color_scale_dialog(self):
        """顯示顏色比例尺設定對話框"""
        self._show_pyvista_color_scale_dialog()

    def _show_pyvista_color_scale_dialog(self):
        """顯示 PyVista 專用的顏色比例尺設定對話框"""
        dialog = tk.Toplevel(self.parent_frame)
        dialog.title("PyVista 顏色比例尺設定")
        dialog.geometry("480x520")
        dialog.resizable(True, True)
        dialog.transient(self.parent_frame)
        dialog.grab_set()

        # 主框架
        main_frame = ttk.Frame(dialog)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)

        # 說明
        info_label = ttk.Label(
            main_frame,
            text="設定 PyVista 檢視器的顏色映射最大距離比例尺\n顏色區間會根據此設定自動調整",
            font=("Arial", 10),
        )
        info_label.pack(pady=10)

        # 當前狀態
        current_max = self.viewer.color_mapper.current_max_distance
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

        # 應用按鈕
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(15, 0))

        def apply_settings():
            if not auto_var.get():
                # 手動模式：設定固定的最大距離
                self.viewer.color_mapper.set_max_distance(max_distance_var.get())

            # 更新 PyVista 檢視器的顏色映射
            self.viewer.update_color_mapper(self.viewer.color_mapper)
            # 更新顏色對照顯示
            self._update_color_legend_display()
            dialog.destroy()

        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(
            side=tk.RIGHT, padx=(5, 0)
        )
        ttk.Button(button_frame, text="應用", command=apply_settings).pack(
            side=tk.RIGHT, padx=(5, 5)
        )

    def _reset_color_mapping(self):
        """重置顏色映射為預設值"""
        from src.data.color_mapper import DistanceColorMapper

        self.viewer.color_mapper = DistanceColorMapper()
        # 更新 PyVista 檢視器的顏色映射
        self.viewer.update_color_mapper(self.viewer.color_mapper)
        # 更新顏色對照顯示
        self._update_color_legend_display()

    def _toggle_picking(self):
        """切換點選功能"""
        if self.viewer.picking_enabled:
            self.viewer.disable_point_picking()
        else:
            self.viewer.enable_point_picking()

    def _show_3d_window(self):
        """顯示帶有完整工具列的 3D 視窗（控制面板版本）"""
        try:
            # 直接調用 PyVistaViewer 的工具列顯示方法
            self.viewer._show_standalone_window()
        except Exception as e:
            messagebox.showerror("3D 視窗錯誤", f"無法顯示 3D 視窗:\n{e}")

    def _take_screenshot(self):
        """擷取截圖"""
        try:
            filename = self.viewer.take_screenshot()
            if filename:
                messagebox.showinfo("截圖成功", f"截圖已保存:\n{filename}")
            else:
                messagebox.showwarning("截圖失敗", "無法生成截圖")
        except Exception as e:
            messagebox.showerror("截圖錯誤", f"截圖失敗:\n{e}")

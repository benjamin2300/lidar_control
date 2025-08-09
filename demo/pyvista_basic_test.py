#!/usr/bin/env python3
"""
PyVista 基礎功能測試程式
用於驗證 PyVista 檢視器的基本功能和 Tkinter 整合
"""

import sys
import os
import numpy as np
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time

# 添加 src 目錄到 Python 路徑
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

try:
    from gui.pyvista_viewer import PyVistaViewer, PyVistaControlPanel
    PYVISTA_AVAILABLE = True
except ImportError as e:
    print(f"PyVista 匯入失敗: {e}")
    PYVISTA_AVAILABLE = False


class PyVistaBasicTest:
    """PyVista 基礎功能測試類別"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("PyVista 基礎功能測試")
        self.root.geometry("1000x900")
        
        self.viewer = None
        self.control_panel = None
        self.test_data = None
        
        self.setup_ui()
        self.generate_test_data()
        
    def setup_ui(self):
        """設置使用者界面"""
        # 主框架
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 標題
        title_label = ttk.Label(
            main_frame, 
            text="PyVista 3D 點雲檢視器基礎功能測試",
            font=('Arial', 14, 'bold')
        )
        title_label.pack(pady=10)
        
        # 狀態信息
        self.status_label = ttk.Label(main_frame, text="", foreground="blue")
        self.status_label.pack(pady=5)
        
        if not PYVISTA_AVAILABLE:
            error_label = ttk.Label(
                main_frame,
                text="錯誤：PyVista 未正確安裝或匯入失敗",
                foreground="red",
                font=('Arial', 12, 'bold')
            )
            error_label.pack(pady=20)
            
            install_info = ttk.Label(
                main_frame,
                text="請安裝 PyVista 和 pyvistaqt：\n"
                     "pip install pyvista pyvistaqt",
                justify=tk.CENTER
            )
            install_info.pack(pady=10)
            return
            
        # 控制按鈕區域
        control_frame = ttk.LabelFrame(main_frame, text="測試控制")
        control_frame.pack(fill=tk.X, pady=10)
        
        button_frame = ttk.Frame(control_frame)
        button_frame.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Button(
            button_frame, 
            text="初始化檢視器", 
            command=self.init_viewer
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            button_frame, 
            text="載入測試數據 (高斯分布)", 
            command=self.load_test_data
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            button_frame, 
            text="生成隨機點雲 (均勻分布)", 
            command=self.generate_random_cloud
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            button_frame, 
            text="生成球形點雲", 
            command=self.generate_sphere_cloud
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            button_frame, 
            text="測試動畫更新", 
            command=self.test_animation
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            button_frame, 
            text="顯示3D視窗", 
            command=self.show_3d_window
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            button_frame, 
            text="關閉檢視器", 
            command=self.close_viewer
        ).pack(side=tk.LEFT, padx=5)
        
        # 主要內容區域
        content_frame = ttk.Frame(main_frame)
        content_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # 左側：PyVista 檢視器區域
        viewer_frame = ttk.LabelFrame(content_frame, text="PyVista 3D 檢視器")
        viewer_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        self.viewer_container = ttk.Frame(viewer_frame)
        self.viewer_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 右側：控制面板區域 - 增加高度確保所有按鈕可見
        control_panel_frame = ttk.LabelFrame(content_frame, text="控制面板", width=300, height=400)
        control_panel_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(5, 0))
        control_panel_frame.pack_propagate(False)
        
        self.control_container = ttk.Frame(control_panel_frame)
        self.control_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 日誌區域 - 固定高度
        log_frame = ttk.LabelFrame(main_frame, text="測試日誌")
        log_frame.pack(fill=tk.X, pady=10)
        
        # 創建日誌文字框與滾動條
        log_container = ttk.Frame(log_frame)
        log_container.pack(fill=tk.X, padx=10, pady=10)
        
        self.log_text = tk.Text(log_container, height=20, wrap=tk.WORD)
        log_scrollbar = ttk.Scrollbar(log_container, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scrollbar.set)
        
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        log_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.log("PyVista 基礎功能測試程式已啟動")
        
    def log(self, message: str):
        """記錄日誌信息"""
        timestamp = time.strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)
        self.root.update_idletasks()
        print(f"[PyVista Test] {message}")
        
    def update_status(self, message: str):
        """更新狀態信息"""
        self.status_label.config(text=message)
        self.root.update_idletasks()
        
    def generate_test_data(self):
        """生成測試數據"""
        # 創建一個簡單的 3D 點雲數據
        n_points = 1000
        
        # 生成隨機點雲
        np.random.seed(42)  # 固定隨機種子以保證可重現性
        x = np.random.normal(0, 2, n_points)
        y = np.random.normal(0, 2, n_points)
        z = np.random.normal(5, 1, n_points)
        
        self.test_data = {
            'points': np.column_stack([x, y, z]),
            'distances': np.sqrt(x**2 + y**2 + z**2),
            'colors': np.random.random(n_points)
        }
        
        self.log(f"測試數據已生成: {n_points} 個點")
        
    def init_viewer(self):
        """初始化 PyVista 檢視器"""
        try:
            # 檢查是否已經初始化
            if self.viewer is not None:
                self.log("檢視器已經初始化，先關閉舊的檢視器")
                self.close_viewer()
                
            self.update_status("正在初始化 PyVista 檢視器...")
            self.log("開始初始化 PyVista 檢視器")
            
            # 清空容器
            for widget in self.viewer_container.winfo_children():
                widget.destroy()
            for widget in self.control_container.winfo_children():
                widget.destroy()
            
            # 創建檢視器（demo 中不傳遞 color_mapper，使用獨立模式）
            self.viewer = PyVistaViewer(self.viewer_container)
            
            # 創建控制面板
            self.control_panel = PyVistaControlPanel(self.control_container, self.viewer)
            
            self.update_status("PyVista 檢視器初始化完成")
            self.log("PyVista 檢視器初始化成功")
            
        except Exception as e:
            error_msg = f"初始化失敗: {e}"
            self.log(error_msg)
            self.update_status(error_msg)
            messagebox.showerror("初始化錯誤", error_msg)
            
    def load_test_data(self):
        """載入預設的高斯分布測試數據到檢視器"""
        if not self.viewer:
            self.log("錯誤: 請先初始化檢視器")
            return
            
        # 檢查檢視器是否處於活動狀態
        if not self.viewer.is_active():
            self.log("錯誤: 檢視器已關閉或無效，請重新初始化檢視器")
            return
            
        if not self.test_data:
            self.log("錯誤: 測試數據未生成")
            return
            
        try:
            self.update_status("正在載入高斯分布測試數據...")
            self.log("開始載入高斯分布測試數據（固定的測試數據集）")
            
            # 載入點雲數據
            self.viewer.update_point_cloud(
                points=self.test_data['points'],
                distances=self.test_data['distances']
            )
            
            self.update_status("高斯分布測試數據載入完成")
            self.log(f"高斯分布測試數據載入成功: {len(self.test_data['points'])} 個點，中心在 (0,0,5)")
            
        except Exception as e:
            error_msg = f"載入數據失敗: {e}"
            self.log(error_msg)
            self.update_status(error_msg)
            
    def generate_random_cloud(self):
        """生成隨機均匀分布點雲"""
        if not self.viewer:
            self.log("錯誤: 請先初始化檢視器")
            return
            
        # 檢查檢視器是否處於活動狀態
        if not self.viewer.is_active():
            self.log("錯誤: 檢視器已關閉或無效，請重新初始化檢視器")
            return
            
        try:
            self.log("生成新的隨機均勻分布點雲數據")
            
            # 生成隨機點雲（每次都不同）
            n_points = np.random.randint(800, 1500)
            x = np.random.uniform(-8, 8, n_points)
            y = np.random.uniform(-8, 8, n_points)
            z = np.random.uniform(0, 12, n_points)
            
            points = np.column_stack([x, y, z])
            distances = np.sqrt(x**2 + y**2 + z**2)
            
            self.viewer.update_point_cloud(points=points, distances=distances)
            
            bounds = f"範圍: X[-8,8], Y[-8,8], Z[0,12]"
            self.log(f"隨機均勻分布點雲生成完成: {n_points} 個點，{bounds}")
            
        except Exception as e:
            self.log(f"生成隨機點雲失敗: {e}")
            
    def generate_sphere_cloud(self):
        """生成球形點雲"""
        if not self.viewer:
            self.log("錯誤: 請先初始化檢視器")
            return
            
        # 檢查檢視器是否處於活動狀態
        if not self.viewer.is_active():
            self.log("錯誤: 檢視器已關閉或無效，請重新初始化檢視器")
            return
            
        try:
            self.log("生成球形點雲數據")
            
            # 生成球形點雲
            n_points = 1500
            phi = np.random.uniform(0, 2*np.pi, n_points)
            theta = np.random.uniform(0, np.pi, n_points)
            r = np.random.uniform(2, 5, n_points)
            
            x = r * np.sin(theta) * np.cos(phi)
            y = r * np.sin(theta) * np.sin(phi)
            z = r * np.cos(theta) + 5
            
            points = np.column_stack([x, y, z])
            distances = r
            
            self.viewer.update_point_cloud(points=points, distances=distances)
            
            self.log(f"球形點雲生成完成: {n_points} 個點")
            
        except Exception as e:
            self.log(f"生成球形點雲失敗: {e}")
            
    def show_3d_window(self):
        """顯示3D視窗"""
        if not self.viewer:
            self.log("錯誤: 請先初始化檢視器")
            return
            
        # 檢查檢視器是否處於活動狀態
        if not self.viewer.is_active():
            self.log("錯誤: 檢視器已關閉或無效，請重新初始化檢視器")
            return
            
        try:
            self.log("顯示3D視窗")
            if hasattr(self.viewer, '_show_standalone_window'):
                self.viewer._show_standalone_window()
            else:
                self.log("檢視器不支援獨立視窗模式")
        except Exception as e:
            self.log(f"顯示3D視窗失敗: {e}")
    
    def test_animation(self):
        """測試動畫更新功能（安全版本）"""
        if not self.viewer:
            self.log("錯誤: 請先初始化檢視器")
            return
            
        # 檢查檢視器是否處於活動狀態
        if not self.viewer.is_active():
            self.log("錯誤: 檢視器已關閉或無效，請重新初始化檢視器")
            return
            
        # 檢查是否有點雲數據
        if not hasattr(self.viewer, 'current_point_cloud') or self.viewer.current_point_cloud is None:
            self.log("錯誤: 請先載入點雲數據再測試動畫")
            self.log("建議先按「載入測試數據」或「生成隨機點雲」")
            return
            
        self.log("開始安全動畫測試 (5 幀，每 2 秒更新一次)")
        self.log("警告: 由於 OpenGL 上下文問題，使用較慢的更新頻率")
        
        # 獲取當前點雲數據
        try:
            original_points = self.viewer.current_point_cloud.copy()
            self.animation_step = 0
            self.original_points = original_points
            
            # 使用 Tkinter 的 after 方法來安全地更新
            self._animate_step()
            
        except Exception as e:
            self.log(f"動畫初始化失敗: {e}")
            
    def _animate_step(self):
        """單步動畫更新（在主線程中執行）"""
        try:
            # 檢查檢視器是否仍然有效
            if not self.viewer or not self.viewer.is_active():
                self.log("動畫中止: 檢視器已關閉或無效")
                return
                
            if self.animation_step >= 5:
                # 動畫完成，恢復原始點雲
                self.viewer.update_point_cloud(points=self.original_points)
                self.log("安全動畫測試完成，已恢復原始點雲")
                return
                
            # 時間參數
            t = self.animation_step * 1.257  # π/2.5 的倍數
            
            # 對原始點雲進行旋轉變換
            cos_t = np.cos(t)
            sin_t = np.sin(t)
            
            # Z軸旋轉矩陣
            x_rot = self.original_points[:, 0] * cos_t - self.original_points[:, 1] * sin_t
            y_rot = self.original_points[:, 0] * sin_t + self.original_points[:, 1] * cos_t
            z_rot = self.original_points[:, 2]
            
            # 重新組合點雲
            rotated_points = np.column_stack([x_rot, y_rot, z_rot])
            
            # 動態顏色映射 - 基於時間和位置
            time_colors = np.sin(np.sqrt(x_rot**2 + y_rot**2) + t * 2) * 0.5 + 0.5
            
            # 更新點雲
            self.viewer.update_point_cloud(points=rotated_points, distances=time_colors)
            
            # 更新進度
            self.log(f"動畫進度: {self.animation_step + 1}/5 幀")
            
            self.animation_step += 1
            
            # 安排下一步更新
            self.root.after(2000, self._animate_step)  # 2 秒後執行下一步
            
        except Exception as e:
            self.log(f"動畫步驟失敗: {e}")
            # 嘗試恢復原始狀態
            try:
                if hasattr(self, 'original_points'):
                    self.viewer.update_point_cloud(points=self.original_points)
                    self.log("已嘗試恢復原始點雲")
            except:
                self.log("恢復原始點雲也失敗，建議重新初始化檢視器")
        
    def close_viewer(self):
        """關閉檢視器"""
        if self.viewer:
            try:
                # 調用 viewer 的 close 方法，它會清理 UI 並設置關閉狀態
                self.viewer.close()
                
                # 清除控制面板
                if self.control_panel:
                    try:
                        for widget in self.control_container.winfo_children():
                            widget.destroy()
                        self.control_panel = None
                    except Exception as control_error:
                        self.log(f"清除控制面板失敗: {control_error}")
                
                # 設置為 None
                self.viewer = None
                
                self.log("PyVista 檢視器已完全關閉")
                self.update_status("檢視器已關閉 - 請重新初始化以使用功能")
                
            except Exception as e:
                self.log(f"關閉檢視器失敗: {e}")
                # 即使失敗也要設置為 None，避免狀態不一致
                self.viewer = None
                self.control_panel = None
        else:
            self.log("檢視器未初始化")
            
    def run(self):
        """運行測試程式"""
        try:
            self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
            self.root.mainloop()
        except Exception as e:
            print(f"運行錯誤: {e}")
            
    def on_closing(self):
        """關閉視窗時的處理"""
        self.close_viewer()
        self.root.destroy()


def main():
    """主函數"""
    print("=" * 50)
    print("PyVista 基礎功能測試程式")
    print("=" * 50)
    print()
    
    if not PYVISTA_AVAILABLE:
        print("錯誤: PyVista 未正確安裝")
        print("請執行以下命令安裝:")
        print("pip install pyvista pyvistaqt")
        print()
        
    print("功能測試項目:")
    print("1. PyVista 檢視器初始化")
    print("2. 基本點雲顯示")
    print("3. 顏色映射功能")
    print("4. 點雲大小調整")
    print("5. 視角控制")
    print("6. 即時數據更新")
    print("7. 動畫效果測試")
    print()
    print("啟動測試程式...")
    
    try:
        app = PyVistaBasicTest()
        app.run()
    except Exception as e:
        print(f"程式運行錯誤: {e}")
        input("按 Enter 鍵退出...")


if __name__ == "__main__":
    main()
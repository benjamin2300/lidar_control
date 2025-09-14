"""
距離顏色映射器模組
支援離散顏色和連續漸變兩種模式
"""

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import tkinter as tk
from tkinter import ttk
from typing import List, Tuple, Optional, Dict, Any


class DistanceColorMapper:
    """距離顏色映射器類別"""

    def __init__(self):
        # 模式設定
        self.gradient_mode = True  # 預設使用漸變模式

        # 定義8種基本顏色和2種亮度（離散模式用）
        self.base_colors = [
            'red',        # 紅色
            'darkorange', # 橙色
            'gold',       # 黃色
            'green',      # 綠色
            'cyan',       # 青色
            'blue',       # 藍色
            'purple',     # 紫色
            'hotpink'     # 粉紅色
        ]

        # 創建16種顏色（8種基本色×2種亮度）（離散模式用）
        self.colors = []
        for base_color in self.base_colors:
            # 正常亮度
            self.colors.append(base_color)
            # 深色版本
            if base_color == 'red':
                self.colors.append('darkred')
            elif base_color == 'darkorange':
                self.colors.append('chocolate')
            elif base_color == 'gold':
                self.colors.append('darkgoldenrod')
            elif base_color == 'green':
                self.colors.append('darkgreen')
            elif base_color == 'cyan':
                self.colors.append('darkcyan')
            elif base_color == 'blue':
                self.colors.append('darkblue')
            elif base_color == 'purple':
                self.colors.append('indigo')
            elif base_color == 'hotpink':
                self.colors.append('deeppink')

        # 離散模式設定
        self.distance_per_color = 2.0  # 每2公尺變換一種顏色
        self.max_distance_for_colors = 32.0  # 32公尺內使用不同顏色
        self.overflow_color = 'deeppink'  # 超過32公尺使用的顏色

        # 漸變模式設定
        self.gradient_colormap = 'viridis'  # 預設使用 viridis
        self.custom_gradient_colors = ['blue', 'green', 'yellow', 'red']  # 自定義漸變

        # 當前比例尺設定（用於動態調整）
        self.current_max_distance = 200.0  # 預設最大距離

        print(f"[DistanceColorMapper] 初始化完成，模式: {'漸變' if self.gradient_mode else '離散'}")
        if not self.gradient_mode:
            print(f"[DistanceColorMapper] 離散模式: 共 {len(self.colors)} 種顏色")
    
    def map_distances_to_colors(self, distances: np.ndarray) -> np.ndarray:
        """
        將距離數組映射到顏色索引
        
        Args:
            distances: 距離數組
            
        Returns:
            顏色索引數組
        """
        # 計算顏色索引
        color_indices = np.floor(distances / self.distance_per_color).astype(int)
        
        # 限制在有效範圍內
        color_indices = np.clip(color_indices, 0, len(self.colors) - 1)
        
        # 超過32公尺的部分使用最後一種顏色
        overflow_mask = distances > self.max_distance_for_colors
        color_indices[overflow_mask] = len(self.colors) - 1
        
        return color_indices
    
    def get_color_for_distance(self, distance: float) -> str:
        """
        獲取指定距離對應的顏色名稱
        
        Args:
            distance: 距離值
            
        Returns:
            顏色名稱字符串
        """
        if distance > self.max_distance_for_colors:
            return self.overflow_color
        
        color_index = int(np.floor(distance / self.distance_per_color))
        color_index = np.clip(color_index, 0, len(self.colors) - 1)
        
        return self.colors[color_index]
    
    def plot_distance_colors(self, ax, distances: np.ndarray, x: np.ndarray,
                           y: np.ndarray, z: Optional[np.ndarray] = None,
                           point_size: float = 1.0):
        """
        在給定的軸上繪製距離顏色映射的點雲

        Args:
            ax: matplotlib 軸對象
            distances: 距離數組
            x, y: 點雲的 X, Y 座標
            z: 點雲的 Z 座標（3D 繪圖時使用）
            point_size: 點的大小

        Returns:
            matplotlib ScalarMappable 對象（用於創建 colorbar）
        """
        if len(distances) == 0:
            return None

        if self.gradient_mode:
            # 漸變模式：使用連續顏色映射
            max_distance = np.max(distances) * 1.1
            cmap = self.get_colormap()

            if z is not None:
                # 3D 繪圖
                scatter = ax.scatter(x, y, z, c=distances, cmap=cmap,
                                   s=point_size, alpha=0.6, edgecolors='none',
                                   vmin=0, vmax=max_distance)
            else:
                # 2D 繪圖
                scatter = ax.scatter(x, y, c=distances, cmap=cmap,
                                   s=point_size, alpha=0.6, edgecolors='none',
                                   vmin=0, vmax=max_distance)

            return scatter
        else:
            # 離散模式：使用原有邏輯
            color_indices = self.map_distances_to_colors(distances)

            for color_idx in np.unique(color_indices):
                mask = color_indices == color_idx
                if not np.any(mask):
                    continue

                color = self.colors[color_idx]

                if z is not None:
                    # 3D 繪圖
                    ax.scatter(x[mask], y[mask], z[mask],
                              c=color, s=point_size, alpha=0.6, edgecolors='none')
                else:
                    # 2D 繪圖
                    ax.scatter(x[mask], y[mask],
                              c=color, s=point_size, alpha=0.6, edgecolors='none')

            return None
    
    def get_legend_info(self) -> List[Tuple[str, str]]:
        """
        獲取顏色圖例信息
        
        Returns:
            [(距離範圍文字, 顏色名稱), ...] 的列表
        """
        legend_info = []
        
        for i, color in enumerate(self.colors):
            start_dist = i * self.distance_per_color
            end_dist = (i + 1) * self.distance_per_color
            
            if start_dist >= self.max_distance_for_colors:
                break
                
            if end_dist > self.max_distance_for_colors:
                range_text = f"{start_dist:.0f}m+"
            else:
                range_text = f"{start_dist:.0f}-{end_dist:.0f}m"
            
            legend_info.append((range_text, color))
        
        # 添加溢出範圍
        legend_info.append((f"{self.max_distance_for_colors:.0f}m+", self.overflow_color))
        
        return legend_info
    
    def create_custom_colormap(self):
        """創建自定義漸變顏色映射"""
        return mcolors.LinearSegmentedColormap.from_list(
            'custom_gradient', self.custom_gradient_colors, N=256
        )

    def get_colormap(self):
        """獲取當前的顏色映射"""
        if self.gradient_mode:
            if self.gradient_colormap == 'custom':
                return self.create_custom_colormap()
            else:
                return plt.cm.get_cmap(self.gradient_colormap)
        else:
            # 離散模式時返回預設
            return plt.cm.get_cmap('viridis')

    def generate_smart_ticks(self, max_distance: float, n_ticks: int = 6) -> np.ndarray:
        """
        生成智能刻度分布

        Args:
            max_distance: 最大距離
            n_ticks: 刻度數量（預設6個）

        Returns:
            刻度值數組
        """
        if max_distance <= 30:
            # 近距離：線性分布，但確保包含整數
            ticks = np.linspace(0, max_distance, n_ticks)
            # 嘗試調整到較好的數值
            if max_distance <= 20:
                step = max_distance / (n_ticks - 1)
                if step > 2:
                    rounded_step = round(step)
                    ticks = np.arange(0, max_distance + rounded_step, rounded_step)[:n_ticks]
                    if len(ticks) < n_ticks:
                        ticks = np.append(ticks, max_distance)
                        ticks = ticks[:n_ticks]

        elif max_distance <= 100:
            # 中距離：按百分比但取整到5的倍數
            percentages = np.linspace(0, 1, n_ticks)
            ticks = percentages * max_distance
            # 取整到5的倍數
            ticks = np.round(ticks / 5) * 5
            ticks[0] = 0  # 確保起點為0
            ticks[-1] = max_distance  # 確保終點為最大值

        else:
            # 遠距離：取整到10或20的倍數
            step = max_distance / (n_ticks - 1)
            if step >= 20:
                rounded_step = round(step / 20) * 20
            else:
                rounded_step = round(step / 10) * 10

            ticks = np.arange(0, max_distance + rounded_step, rounded_step)[:n_ticks]
            if len(ticks) < n_ticks:
                ticks = np.append(ticks, max_distance)
                ticks = ticks[:n_ticks]

        # 確保不重複且遞增
        ticks = np.unique(ticks)
        if len(ticks) < n_ticks:
            # 如果去重後數量不足，補充線性分布
            additional = np.linspace(0, max_distance, n_ticks)
            ticks = np.unique(np.concatenate([ticks, additional]))[:n_ticks]
        elif len(ticks) > n_ticks:
            # 如果超過，選擇最均勻的子集
            indices = np.linspace(0, len(ticks) - 1, n_ticks, dtype=int)
            ticks = ticks[indices]

        return ticks[:n_ticks]

    def set_max_distance(self, max_distance: float):
        """設置當前最大距離比例尺"""
        self.current_max_distance = max_distance
        print(f"[DistanceColorMapper] 設置最大距離比例尺: {max_distance:.1f}m")

    def set_gradient_mode(self, gradient_mode: bool):
        """設置顯示模式"""
        old_mode = self.gradient_mode
        self.gradient_mode = gradient_mode
        mode_text = "漸變" if gradient_mode else "離散"
        print(f"[DistanceColorMapper] 切換到{mode_text}模式")

        # 返回是否發生了變化
        return old_mode != gradient_mode
    
    def show_color_mapping_dialog(self, parent):
        """顯示顏色映射設定對話框"""
        dialog = tk.Toplevel(parent)
        dialog.title("距離顏色映射設定")
        dialog.geometry("500x600")
        dialog.transient(parent)
        dialog.grab_set()
        
        # 主框架
        main_frame = ttk.Frame(dialog)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
        
        # 說明
        info_label = ttk.Label(
            main_frame,
            text="距離顏色映射設定\n每2公尺變換一種顏色，共16種顏色\n0-32公尺使用不同顏色，超過32公尺使用固定顏色",
            font=("Arial", 10),
            justify=tk.CENTER
        )
        info_label.pack(pady=10)
        
        # 顏色預覽框架
        preview_frame = ttk.LabelFrame(main_frame, text="顏色預覽", padding=10)
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # 創建顏色預覽網格
        legend_info = self.get_legend_info()
        
        # 創建滾動框架
        canvas = tk.Canvas(preview_frame, height=300)
        scrollbar = ttk.Scrollbar(preview_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        # 添加顏色預覽項目
        for i, (range_text, color) in enumerate(legend_info):
            item_frame = ttk.Frame(scrollable_frame)
            item_frame.pack(fill=tk.X, pady=2)
            
            # 顏色方塊
            color_canvas = tk.Canvas(item_frame, width=30, height=20, highlightthickness=1)
            color_canvas.pack(side=tk.LEFT, padx=(0, 10))
            
            try:
                color_canvas.create_rectangle(0, 0, 30, 20, fill=color, outline="black")
            except:
                color_canvas.create_rectangle(0, 0, 30, 20, fill="gray", outline="black")
            
            # 範圍標籤
            range_label = ttk.Label(item_frame, text=range_text, font=("Arial", 9))
            range_label.pack(side=tk.LEFT, anchor="w")
        
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 設定框架
        settings_frame = ttk.LabelFrame(main_frame, text="映射設定", padding=10)
        settings_frame.pack(fill=tk.X, pady=10)
        
        # 距離間隔設定
        distance_frame = ttk.Frame(settings_frame)
        distance_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(distance_frame, text="顏色變換間隔:").pack(side=tk.LEFT)
        distance_var = tk.DoubleVar(value=self.distance_per_color)
        distance_entry = ttk.Entry(distance_frame, textvariable=distance_var, width=8)
        distance_entry.pack(side=tk.LEFT, padx=5)
        ttk.Label(distance_frame, text="公尺").pack(side=tk.LEFT)
        
        # 最大彩色距離設定
        max_color_frame = ttk.Frame(settings_frame)
        max_color_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(max_color_frame, text="彩色映射最大距離:").pack(side=tk.LEFT)
        max_color_var = tk.DoubleVar(value=self.max_distance_for_colors)
        max_color_entry = ttk.Entry(max_color_frame, textvariable=max_color_var, width=8)
        max_color_entry.pack(side=tk.LEFT, padx=5)
        ttk.Label(max_color_frame, text="公尺").pack(side=tk.LEFT)
        
        # 按鈕框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=10)
        
        def apply_settings():
            self.distance_per_color = distance_var.get()
            self.max_distance_for_colors = max_color_var.get()
            print(f"[DistanceColorMapper] 設定已更新: 間隔={self.distance_per_color}m, 最大距離={self.max_distance_for_colors}m")
            dialog.destroy()
        
        def reset_settings():
            self.distance_per_color = 2.0
            self.max_distance_for_colors = 32.0
            distance_var.set(2.0)
            max_color_var.set(32.0)
        
        ttk.Button(button_frame, text="重置", command=reset_settings).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.RIGHT, padx=5)
        ttk.Button(button_frame, text="應用", command=apply_settings).pack(side=tk.RIGHT, padx=5)
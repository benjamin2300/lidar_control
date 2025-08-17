#!/usr/bin/env python3
"""
PyVista MenuBar 和互動功能測試
測試如何顯示 PyVista 的選單列和完整互動功能
"""

import numpy as np
import pyvista as pv
import pyvistaqt as pvqt

def test_pyvista_with_menubar():
    """測試帶有選單列的 PyVista 視窗"""
    print("=== 測試 PyVista 完整選單列功能 ===")
    
    # 創建測試點雲數據
    n_points = 2000
    points = np.random.rand(n_points, 3) * 20
    point_cloud = pv.PolyData(points)
    
    # 添加一些測試數據
    distances = np.sqrt(np.sum((points - np.mean(points, axis=0))**2, axis=1))
    point_cloud.point_data["距離"] = distances
    point_cloud.point_data["高度"] = points[:, 2]
    
    print(f"創建了 {n_points} 個測試點")
    
    # 方法1: 使用 BackgroundPlotter 顯示完整功能
    print("\n--- 方法1: BackgroundPlotter 完整功能 ---")
    try:
        plotter = pvqt.BackgroundPlotter(
            show=True,                    # 立即顯示
            window_size=(1200, 800),      # 視窗大小
            toolbar=True,                 # 啟用工具列
            menu_bar=True,                # 啟用選單列 ← 重點！
            editor=True,                  # 啟用編輯器面板
            auto_update=True,             # 自動更新
            title="PyVista 完整功能測試"   # 視窗標題
        )
        
        # 設置背景
        plotter.set_background("lightgray")
        
        # 添加點雲
        plotter.add_points(
            point_cloud,
            scalars="距離",
            cmap='rainbow',
            point_size=3.0,
            show_scalar_bar=True,
            scalar_bar_args={
                "title": "距離值",
                "n_labels": 6,
                "vertical": True,
                "position_x": 0.85,
                "position_y": 0.1,
                "width": 0.12,
                "height": 0.7
            }
        )
        
        # 添加坐標軸
        plotter.add_axes(
            xlabel="X軸", 
            ylabel="Y軸", 
            zlabel="Z軸",
            line_width=4
        )
        
        # 設置視角
        plotter.view_isometric()
        
        print("✓ BackgroundPlotter 已顯示")
        print("選單列功能包含：")
        print("  - File 選單：打開/保存/匯出功能")
        print("  - View 選單：視角控制、渲染選項")
        print("  - Tools 選單：測量工具、選取工具")
        print("  - Help 選單：幫助和快捷鍵")
        
        return plotter
        
    except Exception as e:
        print(f"BackgroundPlotter 失敗: {e}")
        return None

def test_standard_plotter_with_controls():
    """測試標準 Plotter 的互動控制"""
    print("\n--- 方法2: 標準 Plotter 互動控制 ---")
    
    try:
        # 創建測試數據
        points = np.random.rand(1000, 3) * 15
        point_cloud = pv.PolyData(points)
        point_cloud.point_data["值"] = np.random.rand(1000)
        
        # 創建標準 plotter
        plotter = pv.Plotter(window_size=(1000, 700))
        plotter.set_background("white")
        
        # 添加點雲
        plotter.add_points(
            point_cloud,
            scalars="值",
            cmap='viridis',
            point_size=4.0,
            show_scalar_bar=True
        )
        
        # 添加坐標軸
        plotter.add_axes()
        
        # 設置視角
        plotter.view_isometric()
        
        print("✓ 標準 Plotter 準備顯示")
        print("互動控制：")
        print("  - 滑鼠左鍵拖拽：旋轉")
        print("  - 滑鼠右鍵拖拽：縮放")
        print("  - 滑鼠中鍵拖拽：平移")
        print("  - 滑鼠滾輪：縮放")
        print("  - 'r' 鍵：重置視角")
        print("  - 'q' 鍵：退出")
        
        # 顯示並啟用完整互動
        plotter.show(
            interactive=True,       # 啟用互動模式
            auto_close=False,       # 不自動關閉
            window_size=(1000, 700) # 視窗大小
        )
        
        print("✓ 標準 Plotter 顯示完成")
        
    except Exception as e:
        print(f"標準 Plotter 失敗: {e}")

def test_plotter_with_custom_menu():
    """測試帶有自訂選單的 Plotter"""
    print("\n--- 方法3: 自訂選單功能 ---")
    
    try:
        # 創建 BackgroundPlotter 並自訂選單
        plotter = pvqt.BackgroundPlotter(
            show=False,  # 先不顯示，等設定完成
            window_size=(1100, 750),
            menu_bar=True,
            toolbar=True
        )
        
        # 創建測試數據
        points = np.random.rand(1500, 3) * 25
        point_cloud = pv.PolyData(points)
        point_cloud.point_data["測試數據"] = np.sin(points[:, 0]) * np.cos(points[:, 1])
        
        # 添加點雲
        plotter.add_points(
            point_cloud,
            scalars="測試數據",
            cmap='coolwarm',
            point_size=2.5,
            show_scalar_bar=True
        )
        
        # 添加一些額外的物件
        sphere = pv.Sphere(center=(10, 10, 10), radius=2)
        plotter.add_mesh(sphere, color="red", opacity=0.6)
        
        # 添加文字
        plotter.add_text("PyVista 選單測試", font_size=14, position="upper_left")
        
        # 設置視角
        plotter.view_isometric()
        
        # 現在顯示
        plotter.show()
        
        print("✓ 自訂選單 Plotter 已顯示")
        print("可用的選單功能：")
        print("  - 檔案操作：截圖、匯出")
        print("  - 視圖控制：不同視角、渲染模式")
        print("  - 工具：測量、選取、編輯")
        
        return plotter
        
    except Exception as e:
        print(f"自訂選單 Plotter 失敗: {e}")
        return None

def main():
    """主測試函數"""
    print("PyVista MenuBar 和互動功能測試")
    print("=" * 50)
    
    print("\n請選擇測試方法：")
    print("1. BackgroundPlotter 完整功能（推薦）")
    print("2. 標準 Plotter 互動控制")
    print("3. 自訂選單功能")
    print("4. 全部測試")
    
    try:
        choice = input("\n請輸入選項 (1-4) 或直接按 Enter 使用預設: ").strip()
        
        if choice == "" or choice == "1":
            print("\n執行 BackgroundPlotter 完整功能測試...")
            plotter = test_pyvista_with_menubar()
            if plotter:
                input("\n視窗已顯示，按 Enter 繼續...")
                
        elif choice == "2":
            print("\n執行標準 Plotter 測試...")
            test_standard_plotter_with_controls()
            
        elif choice == "3":
            print("\n執行自訂選單測試...")
            plotter = test_plotter_with_custom_menu()
            if plotter:
                input("\n視窗已顯示，按 Enter 繼續...")
                
        elif choice == "4":
            print("\n執行全部測試...")
            
            print("\n第一個測試：BackgroundPlotter")
            plotter1 = test_pyvista_with_menubar()
            if plotter1:
                input("按 Enter 繼續下一個測試...")
            
            print("\n第二個測試：標準 Plotter")
            test_standard_plotter_with_controls()
            
            print("\n第三個測試：自訂選單")
            plotter3 = test_plotter_with_custom_menu()
            if plotter3:
                input("按 Enter 結束測試...")
        else:
            print("無效選項，使用預設測試...")
            test_pyvista_with_menubar()
            
    except KeyboardInterrupt:
        print("\n\n測試被用戶中斷")
    except Exception as e:
        print(f"\n測試過程中發生錯誤: {e}")

if __name__ == "__main__":
    main()
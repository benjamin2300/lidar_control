import numpy as np
import math
from typing import Dict, Any


class TestDataGenerator:
    """測試資料生成器 - 模擬 LiDAR 點雲資料"""

    def __init__(self):
        # 基本參數
        self.h_resolution = 600  # 水平解析度
        self.v_resolution = 300  # 垂直解析度
        self.h_fov = 60.0  # 水平視場角 (度)
        self.v_fov = 30.0  # 垂直視場角 (度)

        # 角度範圍
        self.h_angles = np.linspace(-30.0, 30.0, self.h_resolution)  # 水平角度 -30° 到 +30°
        self.v_angles = np.linspace(15.0, -15.0, self.v_resolution)  # 垂直角度 +15° 到 -15°

        # 雜訊參數
        self.noise_level = 0.01  # 距離雜訊等級
        self.missing_points_ratio = 0.05  # 缺失點比例

        # 動畫參數
        self.animation_time = 0.0
        self.animation_speed = 1.0

        # 目前場景
        self.current_scene = "flat_ground"

        print(f"[測試資料生成器] 初始化完成 - 解析度: {self.h_resolution}x{self.v_resolution}")

    def set_scene(self, scene_name: str) -> None:
        """設定測試場景"""
        available_scenes = [
            "flat_ground",
            "room_environment",
            "sphere_objects",
            "random_points",
            "moving_objects",
            "stairs",
            "cylinder",
        ]

        if scene_name in available_scenes:
            self.current_scene = scene_name
            print(f"[測試資料生成器] 切換場景: {scene_name}")
        else:
            print(f"[測試資料生成器] 錯誤 - 未知場景: {scene_name}")
            print(f"可用場景: {available_scenes}")

    def set_noise_level(self, level: float) -> None:
        """設定雜訊等級 (0.0 - 1.0)"""
        self.noise_level = max(0.0, min(1.0, level))
        print(f"[測試資料生成器] 雜訊等級設為: {self.noise_level}")

    def set_missing_points_ratio(self, ratio: float) -> None:
        """設定缺失點比例 (0.0 - 1.0)"""
        self.missing_points_ratio = max(0.0, min(1.0, ratio))
        print(f"[測試資料生成器] 缺失點比例設為: {self.missing_points_ratio}")

    def generate_point_cloud(self) -> np.ndarray:
        """生成測試點雲資料"""
        self.animation_time += 0.3 * self.animation_speed  # 增加動畫速度讓移動更明顯

        # 根據場景生成距離數據
        if self.current_scene == "flat_ground":
            distances = self._generate_flat_ground()
        elif self.current_scene == "room_environment":
            distances = self._generate_room_environment()
        elif self.current_scene == "sphere_objects":
            distances = self._generate_sphere_objects()
        elif self.current_scene == "random_points":
            distances = self._generate_random_points()
        elif self.current_scene == "moving_objects":
            distances = self._generate_moving_objects()
        elif self.current_scene == "stairs":
            distances = self._generate_stairs()
        elif self.current_scene == "cylinder":
            distances = self._generate_cylinder()
        else:
            distances = self._generate_flat_ground()

        # 轉換為點雲格式
        point_cloud = self._distances_to_point_cloud(distances)

        return point_cloud

    def _generate_flat_ground(self) -> np.ndarray:
        """生成平坦地面場景"""
        distances = np.zeros((self.v_resolution, self.h_resolution))

        for i, v_angle in enumerate(self.v_angles):
            for j, h_angle in enumerate(self.h_angles):
                if v_angle < 0:  # 只有向下的角度才能掃到地面
                    # 地面高度 z = 0，相機高度 1.5m
                    camera_height = 1.5
                    ground_distance = camera_height / abs(
                        math.sin(math.radians(v_angle))
                    )
                    distances[i, j] = ground_distance
                else:
                    distances[i, j] = 50.0  # 遠距離背景

        return distances

    def _generate_room_environment(self) -> np.ndarray:
        """生成房間環境場景（四面牆 + 地板 + 天花板）"""
        distances = np.zeros((self.v_resolution, self.h_resolution))

        # 房間尺寸
        room_width = 6.0  # X方向
        room_depth = 8.0  # Y方向
        room_height = 3.0  # Z方向
        camera_height = 1.5

        for i, v_angle in enumerate(self.v_angles):
            for j, h_angle in enumerate(self.h_angles):
                v_rad = math.radians(v_angle)
                h_rad = math.radians(h_angle)

                # 計算射線方向
                dx = math.cos(v_rad) * math.cos(h_rad)  # 前方
                dy = math.cos(v_rad) * math.sin(h_rad)  # 左右
                dz = math.sin(v_rad)  # 上下

                # 初始化最近距離為無限大
                min_distance = float("inf")

                # 檢查地板碰撞 (z = 0)
                if dz < 0:
                    t = -camera_height / dz
                    if t > 0:
                        x = t * dx
                        y = t * dy
                        if abs(x) <= room_width / 2 and abs(y) <= room_depth / 2:
                            min_distance = min(min_distance, t)

                # 檢查天花板碰撞 (z = room_height)
                if dz > 0:
                    t = (room_height - camera_height) / dz
                    if t > 0:
                        x = t * dx
                        y = t * dy
                        if abs(x) <= room_width / 2 and abs(y) <= room_depth / 2:
                            min_distance = min(min_distance, t)

                # 檢查前後牆壁碰撞
                if dy > 0:  # 右牆 (y = room_depth/2)
                    t = (room_depth / 2) / dy
                    if t > 0:
                        x = t * dx
                        z = camera_height + t * dz
                        if abs(x) <= room_width / 2 and 0 <= z <= room_height:
                            min_distance = min(min_distance, t)
                elif dy < 0:  # 左牆 (y = -room_depth/2)
                    t = (-room_depth / 2) / dy
                    if t > 0:
                        x = t * dx
                        z = camera_height + t * dz
                        if abs(x) <= room_width / 2 and 0 <= z <= room_height:
                            min_distance = min(min_distance, t)

                # 檢查左右牆壁碰撞
                if dx > 0:  # 前牆 (x = room_width/2)
                    t = (room_width / 2) / dx
                    if t > 0:
                        y = t * dy
                        z = camera_height + t * dz
                        if abs(y) <= room_depth / 2 and 0 <= z <= room_height:
                            min_distance = min(min_distance, t)
                elif dx < 0:  # 後牆 (x = -room_width/2)
                    t = (-room_width / 2) / dx
                    if t > 0:
                        y = t * dy
                        z = camera_height + t * dz
                        if abs(y) <= room_depth / 2 and 0 <= z <= room_height:
                            min_distance = min(min_distance, t)

                # 設定距離
                distances[i, j] = min_distance if min_distance != float("inf") else 50.0

        return distances

    def _generate_sphere_objects(self) -> np.ndarray:
        """生成球體物體場景 - 修復版，減少地面影響，突出球體"""
        distances = np.zeros((self.v_resolution, self.h_resolution))

        # 修復後的球體參數 - 更大更明顯
        spheres = [
            {"center": [4.0, 0.0, 1.2], "radius": 1.2},    # 主球體 - 正前方，更大
            {"center": [3.5, -2.0, 0.8], "radius": 0.8},   # 左側球體 - 在視角內
            {"center": [5.0, 1.5, 1.5], "radius": 1.0},    # 右側球體 - 更高
        ]

        camera_height = 1.5

        for i, v_angle in enumerate(self.v_angles):
            for j, h_angle in enumerate(self.h_angles):
                v_rad = math.radians(v_angle)
                h_rad = math.radians(h_angle)

                # 射線方向
                dx = math.cos(v_rad) * math.cos(h_rad)
                dy = math.cos(v_rad) * math.sin(h_rad)
                dz = math.sin(v_rad)

                min_distance = float("inf")

                # 檢查每個球體碰撞
                for sphere in spheres:
                    cx, cy, cz = sphere["center"]
                    radius = sphere["radius"]

                    # 射線起點到球心的向量
                    oc_x = 0 - cx
                    oc_y = 0 - cy
                    oc_z = camera_height - cz

                    # 二次方程係數
                    a = dx * dx + dy * dy + dz * dz
                    b = 2.0 * (oc_x * dx + oc_y * dy + oc_z * dz)
                    c = oc_x * oc_x + oc_y * oc_y + oc_z * oc_z - radius * radius

                    discriminant = b * b - 4 * a * c

                    if discriminant >= 0:
                        sqrt_discriminant = math.sqrt(discriminant)
                        t1 = (-b - sqrt_discriminant) / (2 * a)
                        t2 = (-b + sqrt_discriminant) / (2 * a)

                        # 取較近的正解
                        if t1 > 0:
                            min_distance = min(min_distance, t1)
                        elif t2 > 0:
                            min_distance = min(min_distance, t2)

                # 限制地面範圍 - 只有在近距離才顯示地面
                if dz < 0:
                    t = -camera_height / dz
                    if t > 0:
                        # 計算地面點位置
                        ground_x = t * dx
                        ground_y = t * dy
                        
                        # 只在球體附近顯示地面（8x8米範圍）
                        if abs(ground_x) <= 8.0 and abs(ground_y) <= 8.0:
                            min_distance = min(min_distance, t)

                # 如果沒有任何碰撞，設為中等距離而非遠距離
                distances[i, j] = min_distance if min_distance != float("inf") else 15.0

        return distances

    def _generate_random_points(self) -> np.ndarray:
        """生成隨機點雲"""
        # 在2-20米範圍內生成隨機距離
        distances = np.random.uniform(2.0, 20.0, (self.v_resolution, self.h_resolution))
        return distances

    def _generate_moving_objects(self) -> np.ndarray:
        """生成移動物體場景 - 修復版，減少地面干擾，突出移動球體"""
        distances = np.zeros((self.v_resolution, self.h_resolution))

        t = self.animation_time  # 使用更簡潔的變數名
        camera_height = 1.5

        # 主球體 - 大圓形軌跡運動，半徑更大且更明顯
        radius_path = 2.0  # 圓形軌跡半徑
        main_center_x = 4.0 + radius_path * math.cos(t * 0.8)  # 圓形軌跡
        main_center_y = radius_path * math.sin(t * 0.8)  # 圓形軌跡
        main_center_z = 1.5 + 0.8 * math.sin(t * 1.2)  # 上下起伏

        main_sphere = {
            "center": [main_center_x, main_center_y, main_center_z], 
            "radius": 1.2  # 增大主球體（1.0 -> 1.2）
        }

        # 副球體 - 8字形軌跡運動
        sec_center_x = 3.0 + 1.8 * math.cos(t * 1.5)  # 水平擺動
        sec_center_y = 2.5 * math.sin(t * 3.0)  # 快速8字形運動
        sec_center_z = 1.2 + 0.5 * math.cos(t * 2.0)  # 垂直振盪

        secondary_sphere = {
            "center": [sec_center_x, sec_center_y, sec_center_z],
            "radius": 0.8  # 增大副球體（0.6 -> 0.8）
        }

        # 檢測兩個球體的碰撞
        spheres = [main_sphere, secondary_sphere]

        for i, v_angle in enumerate(self.v_angles):
            for j, h_angle in enumerate(self.h_angles):
                v_rad = math.radians(v_angle)
                h_rad = math.radians(h_angle)

                dx = math.cos(v_rad) * math.cos(h_rad)
                dy = math.cos(v_rad) * math.sin(h_rad)
                dz = math.sin(v_rad)

                min_distance = float("inf")

                # 檢查每個球體碰撞
                for sphere in spheres:
                    cx, cy, cz = sphere["center"]
                    radius = sphere["radius"]

                    oc_x = 0 - cx
                    oc_y = 0 - cy
                    oc_z = camera_height - cz

                    a = dx * dx + dy * dy + dz * dz
                    b = 2.0 * (oc_x * dx + oc_y * dy + oc_z * dz)
                    c = oc_x * oc_x + oc_y * oc_y + oc_z * oc_z - radius * radius

                    discriminant = b * b - 4 * a * c

                    if discriminant >= 0:
                        sqrt_discriminant = math.sqrt(discriminant)
                        t1 = (-b - sqrt_discriminant) / (2 * a)

                        if t1 > 0:
                            min_distance = min(min_distance, t1)

                # 限制地面範圍 - 只在球體移動區域顯示地面
                if dz < 0:
                    ground_t = -camera_height / dz
                    if ground_t > 0:
                        # 計算地面點位置
                        ground_x = ground_t * dx
                        ground_y = ground_t * dy
                        
                        # 只在移動球體活動區域顯示地面（10x10米範圍）
                        if abs(ground_x - 4.0) <= 5.0 and abs(ground_y) <= 5.0:
                            min_distance = min(min_distance, ground_t)

                # 設定距離，如果沒有碰撞就設為中等距離
                distances[i, j] = min_distance if min_distance != float("inf") else 18.0

        return distances

    def _generate_stairs(self) -> np.ndarray:
        """生成階梯場景"""
        distances = np.zeros((self.v_resolution, self.h_resolution))

        # 階梯參數
        step_width = 0.3  # 階梯深度
        step_height = 0.15  # 階梯高度
        num_steps = 10  # 階梯數量
        camera_height = 1.5

        for i, v_angle in enumerate(self.v_angles):
            for j, h_angle in enumerate(self.h_angles):
                v_rad = math.radians(v_angle)
                h_rad = math.radians(h_angle)

                dx = math.cos(v_rad) * math.cos(h_rad)
                dy = math.cos(v_rad) * math.sin(h_rad)
                dz = math.sin(v_rad)

                min_distance = float("inf")

                # 檢查每個階梯
                for step in range(num_steps):
                    step_x_start = 1.0 + step * step_width
                    step_x_end = step_x_start + step_width
                    step_z = step * step_height

                    # 階梯表面碰撞 (水平面)
                    if dz < 0:
                        t = (step_z - camera_height) / dz
                        if t > 0:
                            x = t * dx
                            y = t * dy
                            if step_x_start <= x <= step_x_end and abs(y) <= 1.0:
                                min_distance = min(min_distance, t)

                    # 階梯前面碰撞 (垂直面)
                    if dx > 0:
                        t = step_x_end / dx
                        if t > 0:
                            y = t * dy
                            z = camera_height + t * dz
                            if abs(y) <= 1.0 and step_z <= z <= step_z + step_height:
                                min_distance = min(min_distance, t)

                distances[i, j] = min_distance if min_distance != float("inf") else 20.0

        return distances

    def _generate_cylinder(self) -> np.ndarray:
        """生成圓柱體場景 - 修復版，更大的圓柱體和限制地面"""
        distances = np.zeros((self.v_resolution, self.h_resolution))

        # 修復後的圓柱體參數 - 更大更明顯
        cylinder_center = [4.0, 0.0]  # X, Y 位置 - 正前方
        cylinder_radius = 1.5  # 增大半徑（原本0.8 -> 1.5）
        cylinder_height = 3.0  # 增加高度（原本2.5 -> 3.0）
        camera_height = 1.5

        for i, v_angle in enumerate(self.v_angles):
            for j, h_angle in enumerate(self.h_angles):
                v_rad = math.radians(v_angle)
                h_rad = math.radians(h_angle)

                dx = math.cos(v_rad) * math.cos(h_rad)
                dy = math.cos(v_rad) * math.sin(h_rad)
                dz = math.sin(v_rad)

                min_distance = float("inf")

                # 圓柱體側面碰撞（2D 圓形在 XY 平面）
                cx, cy = cylinder_center

                # 射線在 XY 平面的投影
                a = dx * dx + dy * dy
                b = 2.0 * (-cx * dx - cy * dy)
                c = cx * cx + cy * cy - cylinder_radius * cylinder_radius

                if a > 1e-6:  # 避免除零
                    discriminant = b * b - 4 * a * c

                    if discriminant >= 0:
                        sqrt_discriminant = math.sqrt(discriminant)
                        t1 = (-b - sqrt_discriminant) / (2 * a)
                        t2 = (-b + sqrt_discriminant) / (2 * a)

                        for t in [t1, t2]:
                            if t > 0:
                                z = camera_height + t * dz
                                if 0 <= z <= cylinder_height:
                                    min_distance = min(min_distance, t)

                # 圓柱體頂部碰撞
                if dz > 0:
                    t = (cylinder_height - camera_height) / dz
                    if t > 0:
                        x = t * dx
                        y = t * dy
                        if (x - cx) ** 2 + (y - cy) ** 2 <= cylinder_radius**2:
                            min_distance = min(min_distance, t)

                # 限制地面範圍 - 只在圓柱體附近顯示地面
                if dz < 0:
                    t = -camera_height / dz
                    if t > 0:
                        # 計算地面點位置
                        ground_x = t * dx
                        ground_y = t * dy
                        
                        # 只在圓柱體附近顯示地面（6x6米範圍）
                        if abs(ground_x - cx) <= 3.0 and abs(ground_y - cy) <= 3.0:
                            min_distance = min(min_distance, t)

                # 如果沒有碰撞，設為中等距離
                distances[i, j] = min_distance if min_distance != float("inf") else 12.0

        return distances

    def _distances_to_point_cloud(self, distances: np.ndarray) -> np.ndarray:
        """將距離數據轉換為點雲格式"""
        points = []

        for i, v_angle in enumerate(self.v_angles):
            for j, h_angle in enumerate(self.h_angles):
                distance = distances[i, j]

                # 加入雜訊
                if self.noise_level > 0:
                    noise = np.random.normal(0, self.noise_level * distance)
                    distance += noise

                # 隨機缺失點
                if np.random.random() < self.missing_points_ratio:
                    continue

                # 轉換為笛卡爾坐標
                v_rad = math.radians(v_angle)
                h_rad = math.radians(h_angle)

                x = distance * math.cos(v_rad) * math.cos(h_rad)  # 前方
                y = distance * math.cos(v_rad) * math.sin(h_rad)  # 左右
                z = distance * math.sin(v_rad)  # 上下

                # 格式：[X, Y, Z, 距離, 水平角度, 垂直角度]
                points.append([x, y, z, distance, h_angle, v_angle])

        if len(points) == 0:
            return np.zeros((0, 6))

        return np.array(points)

    def get_scene_info(self) -> Dict[str, Any]:
        """獲取當前場景資訊"""
        return {
            "current_scene": self.current_scene,
            "noise_level": self.noise_level,
            "missing_points_ratio": self.missing_points_ratio,
            "animation_time": self.animation_time,
            "resolution": f"{self.h_resolution}x{self.v_resolution}",
            "fov": f"H:{self.h_fov}° V:{self.v_fov}°",
        }

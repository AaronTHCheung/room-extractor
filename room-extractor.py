import sys
import json
import math
from typing import List, Tuple
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                               QPushButton, QFileDialog, QHBoxLayout, QScrollArea,
                               QToolBar, QComboBox, QInputDialog, QCheckBox)
from PySide6.QtGui import QPainter, QPen, QColor, QPixmap, QPolygon, QBrush, QFont
from PySide6.QtCore import Qt, QPoint

# ==========================================
# HELPER FUNCTIONS
# ==========================================
def point_to_segment_dist(p: Tuple[int, int], v: Tuple[int, int], w: Tuple[int, int]) -> float:
    px, py = p
    vx, vy = v
    wx, wy = w
    l2 = (wx - vx)**2 + (wy - vy)**2
    if l2 == 0:
        return math.hypot(px - vx, py - vy)
    t = max(0, min(1, ((px - vx) * (wx - vx) + (py - vy) * (wy - vy)) / l2))
    proj_x = vx + t * (wx - vx)
    proj_y = vy + t * (wy - vy)
    return math.hypot(px - proj_x, py - proj_y)

# ==========================================
# FUNCTIONAL DATA STRUCTURES
# ==========================================
class PolygonFeature:
    def __init__(self, points: List[Tuple[int, int]]):
        self.points = points

    def to_dict(self):
        return [{"x": p[0], "y": p[1]} for p in self.points]

# ==========================================
# IMPERATIVE SHELL (UI & Interaction)
# ==========================================
class DrawingCanvas(QWidget):
    def __init__(self, scroll_area: QScrollArea):
        super().__init__()
        self.scroll_area = scroll_area
        self.pixmap = QPixmap()
        self.mode = "Draw Room"
        
        self.fit_to_screen = False
        self.scale_factor = 1.0

        # State Arrays
        self.current_vertices: List[Tuple[int, int]] = []
        self.completed_rooms: List[PolygonFeature] = []
        
        self.current_door_vertices: List[Tuple[int, int]] = []
        self.completed_doors: List[List[Tuple[int, int]]] = []
        
        self.current_column_vertices: List[Tuple[int, int]] = []
        self.completed_columns: List[PolygonFeature] = []

        self.current_route_vertices: List[Tuple[int, int]] = []
        self.completed_routes: List[List[Tuple[int, int]]] = []
        
        self.wall_lengths = [] 

    def load_image(self, path: str):
        self.pixmap = QPixmap(path)
        self.completed_rooms.clear()
        self.completed_doors.clear()
        self.completed_columns.clear()
        self.completed_routes.clear()
        self.wall_lengths.clear()
        self.clear_current_states()
        self.update_size()

    def set_mode(self, mode: str):
        self.mode = mode
        self.clear_current_states()

    def toggle_fit_to_screen(self, state: bool):
        self.fit_to_screen = state
        self.update_size()

    def update_size(self):
        if self.pixmap.isNull(): return
        
        if self.fit_to_screen:
            viewport = self.scroll_area.viewport().size()
            w_ratio = viewport.width() / self.pixmap.width()
            h_ratio = viewport.height() / self.pixmap.height()
            self.scale_factor = min(w_ratio, h_ratio)
            new_w = int(self.pixmap.width() * self.scale_factor)
            new_h = int(self.pixmap.height() * self.scale_factor)
            self.setFixedSize(new_w, new_h)
        else:
            self.scale_factor = 1.0
            self.setFixedSize(self.pixmap.size())
        
        self.update()

    def clear_current_states(self):
        self.current_vertices.clear()
        self.current_door_vertices.clear()
        self.current_column_vertices.clear()
        self.current_route_vertices.clear()
        self.update()

    def mousePressEvent(self, event):
        if self.pixmap.isNull(): return
        
        # Adjust coordinate to original image scale
        pos = (int(event.pos().x() / self.scale_factor), int(event.pos().y() / self.scale_factor))
        btn = event.button()

        if self.mode == "Draw Room":
            if btn == Qt.MouseButton.LeftButton:
                self.current_vertices.append(pos)
            elif btn == Qt.MouseButton.RightButton and len(self.current_vertices) >= 3:
                self.completed_rooms.append(PolygonFeature(list(self.current_vertices)))
                self.current_vertices.clear()
        
        elif self.mode == "Draw Door":
            if btn == Qt.MouseButton.LeftButton:
                self.current_door_vertices.append(pos)
                if len(self.current_door_vertices) == 2:
                    self.completed_doors.append(list(self.current_door_vertices))
                    self.current_door_vertices.clear()

        elif self.mode == "Draw Column":
            if btn == Qt.MouseButton.LeftButton:
                self.current_column_vertices.append(pos)
            elif btn == Qt.MouseButton.RightButton and len(self.current_column_vertices) >= 3:
                self.completed_columns.append(PolygonFeature(list(self.current_column_vertices)))
                self.current_column_vertices.clear()

        elif self.mode == "Draw Route":
            if btn == Qt.MouseButton.LeftButton:
                self.current_route_vertices.append(pos)
            elif btn == Qt.MouseButton.RightButton and len(self.current_route_vertices) >= 2:
                self.completed_routes.append(list(self.current_route_vertices))
                self.current_route_vertices.clear()

        elif self.mode == "Set Wall Length":
            if btn == Qt.MouseButton.LeftButton:
                self._select_wall_and_prompt(pos)

        self.update()

    def _select_wall_and_prompt(self, pos: Tuple[int, int]):
        closest_dist = float('inf')
        best_segment = None

        for room in self.completed_rooms:
            pts = room.points
            n = len(pts)
            for i in range(n):
                v = pts[i]
                w = pts[(i+1)%n]
                dist = point_to_segment_dist(pos, v, w)
                if dist < closest_dist:
                    closest_dist = dist
                    best_segment = (v, w)

        if best_segment and closest_dist < 20:
            length, ok = QInputDialog.getDouble(self, "Wall Length", "Enter the length of the wall:", 0, 0, 100000, 2)
            if ok:
                for w_data in self.wall_lengths:
                    if (w_data['p1'] == best_segment[0] and w_data['p2'] == best_segment[1]) or \
                       (w_data['p1'] == best_segment[1] and w_data['p2'] == best_segment[0]):
                        w_data['length'] = length
                        self.update()
                        return
                
                self.wall_lengths.append({
                    "p1": best_segment[0],
                    "p2": best_segment[1],
                    "length": length
                })

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.scale(self.scale_factor, self.scale_factor)

        if not self.pixmap.isNull():
            painter.drawPixmap(0, 0, self.pixmap)

        # Draw Completed Rooms (Green)
        painter.setPen(QPen(QColor(0, 255, 0), 2))
        painter.setBrush(QBrush(QColor(0, 255, 0, 50)))
        for room in self.completed_rooms:
            poly = QPolygon([QPoint(*p) for p in room.points])
            painter.drawPolygon(poly)

        # Draw Completed Columns (Blue)
        painter.setPen(QPen(QColor(0, 0, 255), 2))
        painter.setBrush(QBrush(QColor(0, 0, 255, 100)))
        for col in self.completed_columns:
            poly = QPolygon([QPoint(*p) for p in col.points])
            painter.drawPolygon(poly)

        # Draw Completed Doors (Red Lines)
        painter.setPen(QPen(QColor(255, 0, 0), 4))
        for door in self.completed_doors:
            painter.drawLine(QPoint(*door[0]), QPoint(*door[1]))

        # Draw Completed Routes (Magenta Lines)
        painter.setPen(QPen(QColor(255, 0, 255), 3))
        for route in self.completed_routes:
            for i in range(len(route) - 1):
                painter.drawLine(QPoint(*route[i]), QPoint(*route[i+1]))

        # Highlight Walls with Specified Lengths (Cyan + Text)
        font = QFont("Arial", max(10, int(12 / self.scale_factor)), QFont.Bold)
        painter.setFont(font)
        for w_data in self.wall_lengths:
            p1, p2 = w_data['p1'], w_data['p2']
            length = w_data['length']
            
            painter.setPen(QPen(QColor(0, 255, 255), 4))
            painter.drawLine(QPoint(*p1), QPoint(*p2))
            
            mid_x = (p1[0] + p2[0]) / 2
            mid_y = (p1[1] + p2[1]) / 2
            painter.setPen(QPen(QColor(0, 0, 0), 1))
            painter.drawText(int(mid_x), int(mid_y), str(length))

        # --- Draw Active Shapes ---
        painter.setPen(QPen(QColor(255, 165, 0), 2))
        painter.setBrush(QBrush(QColor(255, 165, 0, 50)))

        active_vertices = []
        if self.mode == "Draw Room": active_vertices = self.current_vertices
        elif self.mode == "Draw Column": active_vertices = self.current_column_vertices
        elif self.mode == "Draw Door": active_vertices = self.current_door_vertices
        elif self.mode == "Draw Route": active_vertices = self.current_route_vertices

        if active_vertices:
            for i in range(len(active_vertices) - 1):
                painter.drawLine(QPoint(*active_vertices[i]), QPoint(*active_vertices[i+1]))
            
            dot_size = max(2, int(4 / self.scale_factor))
            for pt in active_vertices:
                painter.drawEllipse(QPoint(*pt), dot_size, dot_size)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Manual Polygon Extractor")

        self.scroll = QScrollArea()
        self.canvas = DrawingCanvas(self.scroll)
        self.scroll.setWidget(self.canvas)
        self.setCentralWidget(self.scroll)

        self.my_toolbar = QToolBar("Controls")
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.my_toolbar)

        buttons_widget = QWidget()
        layout = QHBoxLayout(buttons_widget)
        layout.setContentsMargins(0, 0, 0, 0)

        # Controls
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Draw Room", "Draw Door", "Draw Column", "Draw Route", "Set Wall Length"])
        self.mode_combo.currentTextChanged.connect(self.canvas.set_mode)

        self.fit_checkbox = QCheckBox("Fit to Screen")
        self.fit_checkbox.stateChanged.connect(lambda state: self.canvas.toggle_fit_to_screen(bool(state)))

        btn_load = QPushButton("Load Image")
        btn_load.clicked.connect(self.load_file)

        btn_export = QPushButton("Export JSON")
        btn_export.clicked.connect(self.export_data)

        layout.addWidget(btn_load)
        layout.addWidget(self.mode_combo)
        layout.addWidget(self.fit_checkbox)
        layout.addWidget(btn_export)

        self.my_toolbar.addWidget(buttons_widget)

    def load_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open Image")
        if path: self.canvas.load_image(path)

    def export_data(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Extraction Data", "", "JSON Files (*.json)")
        if not path: return

        data = {
            "rooms": [r.to_dict() for r in self.canvas.completed_rooms],
            "columns": [c.to_dict() for c in self.canvas.completed_columns],
            "routes": [[{"x": p[0], "y": p[1]} for p in route] for route in self.canvas.completed_routes],
            "doors": [{"p1": {"x": d[0][0], "y": d[0][1]}, "p2": {"x": d[1][0], "y": d[1][1]}} for d in self.canvas.completed_doors],
            "walls": [{"p1": {"x": w['p1'][0], "y": w['p1'][1]}, "p2": {"x": w['p2'][0], "y": w['p2'][1]}, "length": w['length']} for w in self.canvas.wall_lengths]
        }

        with open(path, 'w') as f:
            json.dump(data, f, indent=4)
        print(f"Data successfully exported to {path}")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.canvas.update_size()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.resize(1000, 800)
    window.show()
    sys.exit(app.exec())

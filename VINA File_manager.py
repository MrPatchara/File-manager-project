import sys
import os
import sqlite3
import time
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QFileDialog, QTableWidget,
    QTableWidgetItem, QPushButton, QVBoxLayout, QWidget,
    QLineEdit, QMessageBox, QInputDialog, QHBoxLayout,
    QMenu
)
from PyQt5.QtCore import Qt, QPoint
from PyQt5.QtGui import QDragEnterEvent, QDropEvent, QPixmap

DB_NAME = "files_advanced.db"

class AdvancedFileManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ระบบค้นหาและจัดการไฟล์เอกสาร บริษัท วีณาสปอร์ต")
        self.setGeometry(100, 100, 1200, 600)
        # Set window icon (logo)
        from PyQt5.QtGui import QIcon
        self.setWindowIcon(QIcon("logo.png"))

        # State
        self.dark_mode = True
        self.showing_favorites = False

        # Search Box
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("🔍 ค้นหาไฟล์ (ชื่อไฟล์ / รายการ / หมวดหมู่ / ลูกค้า / เวอร์ชัน)...")
        self.search_box.textChanged.connect(self.search_files)

        # Buttons
        self.btn_add_file = QPushButton("➕ เพิ่มไฟล์")
        self.btn_add_file.clicked.connect(self.add_files)

        self.btn_add_folder = QPushButton("📁 เพิ่มโฟลเดอร์")
        self.btn_add_folder.clicked.connect(self.add_folder)

        self.btn_refresh = QPushButton("🔄 รีเฟรช")
        self.btn_refresh.clicked.connect(self.load_files)

        self.btn_toggle_fav = QPushButton("⭐ แสดงรายการโปรด")
        self.btn_toggle_fav.clicked.connect(self.toggle_favorites_view)

        self.btn_toggle_mode = QPushButton("🌗 สลับโหมดสว่าง/มืด")
        self.btn_toggle_mode.clicked.connect(self.toggle_mode)

        self.btn_developer = QPushButton("👨‍💻 นักพัฒนา")
        self.btn_developer.clicked.connect(self.show_developer_info)

        # Buttons Layout
        h_layout = QHBoxLayout()
        h_layout.addWidget(self.btn_add_file)
        h_layout.addWidget(self.btn_add_folder)
        h_layout.addWidget(self.btn_refresh)
        h_layout.addWidget(self.btn_toggle_fav)
        h_layout.addWidget(self.btn_toggle_mode)
        h_layout.addWidget(self.btn_developer)
        h_layout.addStretch()

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels(
            ["ลําดับ", "ชื่อไฟล์", "ชื่อรายการ", "หมวดหมู่", "ชื่อลูกค้า", "เวอร์ชัน", "รายการโปรด", "วันที่แก้ไขไฟล์ล่าสุด"]
        )
        self.table.setColumnHidden(0, True)  # hide ID
        self.table.cellDoubleClicked.connect(self.open_file)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_context_menu)

        # Enable Drag & Drop
        self.setAcceptDrops(True)

        # Main Layout
        layout = QVBoxLayout()
        layout.addWidget(self.search_box)
        layout.addWidget(self.table)
        layout.addLayout(h_layout)

        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

        # Database
        self.conn = sqlite3.connect(DB_NAME)
        self.init_db()

        # Load data and apply style
        self.load_files()
        self.apply_stylesheet()

    # ---------------- Database ----------------
    def init_db(self):
        cur = self.conn.cursor()
        cur.execute('''CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT,
            item_name TEXT,
            filepath TEXT,
            category TEXT,
            client TEXT,
            version TEXT,
            favorite INTEGER DEFAULT 0,
            last_modified TEXT
        )''')
        cur.execute('''CREATE TABLE IF NOT EXISTS category_list (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE
        )''')
        cur.execute('''CREATE TABLE IF NOT EXISTS client_list (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE
        )''')
        self.conn.commit()

    # ---------------- Add Files / Folder ----------------
    def add_files(self):
        file_paths, _ = QFileDialog.getOpenFileNames(self, "เลือกไฟล์")
        if file_paths:
            for file_path in file_paths:
                try:
                    self.save_file(file_path)
                except Exception as e:
                    QMessageBox.warning(self, "ผิดพลาด", f"ไม่สามารถเพิ่ม {file_path}:\n{e}")

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "เลือกโฟลเดอร์")
        if folder:
            files = [os.path.join(folder, f) for f in os.listdir(folder)
                     if os.path.isfile(os.path.join(folder, f))]
            if not files:
                QMessageBox.information(self, "ไม่มีไฟล์", "ไม่พบไฟล์ในโฟลเดอร์นี้.")
                return
            # Ask default metadata for the folder import
            category = self.get_category_input("หมวดหมู่เริ่มต้นสำหรับโฟลเดอร์")
            client = self.get_client_input("ลูกค้าเริ่มต้นสำหรับโฟลเดอร์")
            version, ok = QInputDialog.getText(self, "เวอร์ชันเริ่มต้น", "กรุณาใส่เวอร์ชันเริ่มต้น:")
            if not ok:
                version = ""
            for f in files:
                try:
                    self.save_file(f, category=category, client=client, version=version)
                except Exception as e:
                    QMessageBox.warning(self, "ผิดพลาด", f"ไม่สามารถเพิ่ม {f}:\n{e}")

    # ---------------- Save File ----------------
    def save_file(self, file_path, category=None, client=None, version=None, item_name=None):
        filename = os.path.basename(file_path)
        try:
            last_modified = time.ctime(os.path.getmtime(file_path))
        except Exception:
            last_modified = ""

        # Prompt item name if not provided
        if item_name is None:
            item_name, ok = QInputDialog.getText(self, "ชื่อรายการ", f"กรุณาใส่ชื่อรายการสำหรับ {filename}:")
            if not ok:
                item_name = ""

        # Category / Client / Version prompts when not provided
        if category is None:
            category = self.get_category_input(f"หมวดหมู่ของไฟล์ {filename}")
        if client is None:
            client = self.get_client_input(f"ลูกค้าของไฟล์ {filename}")
        if version is None:
            version, ok = QInputDialog.getText(self, "เวอร์ชัน", f"กรุณาใส่เวอร์ชันของไฟล์ {filename}:")
            if not ok:
                version = ""

        cur = self.conn.cursor()
        if category:
            cur.execute("INSERT OR IGNORE INTO category_list(name) VALUES(?)", (category,))
        if client:
            cur.execute("INSERT OR IGNORE INTO client_list(name) VALUES(?)", (client,))

        # Insert a new record (version control approach: keep record per import)
        cur.execute(
            "INSERT INTO files (filename, item_name, filepath, category, client, version, favorite, last_modified) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (filename, item_name, file_path, category, client, version, 0, last_modified)
        )
        self.conn.commit()
        self.load_files()

    # ---------------- Dropdown Inputs ----------------
    def get_category_input(self, prompt):
        cur = self.conn.cursor()
        cur.execute("SELECT name FROM category_list ORDER BY name")
        categories = [row[0] for row in cur.fetchall()]
        category, ok = QInputDialog.getItem(self, "Category", prompt, categories, editable=True)
        if not ok:
            category = ""
        return category

    def get_client_input(self, prompt):
        cur = self.conn.cursor()
        cur.execute("SELECT name FROM client_list ORDER BY name")
        clients = [row[0] for row in cur.fetchall()]
        client, ok = QInputDialog.getItem(self, "Client", prompt, clients, editable=True)
        if not ok:
            client = ""
        return client

    # ---------------- Load & Search ----------------
    def load_files(self):
        cur = self.conn.cursor()
        if self.showing_favorites:
            cur.execute("""SELECT id, filename, item_name, category, client, version, favorite, last_modified
                           FROM files WHERE favorite=1 ORDER BY last_modified DESC""")
        else:
            cur.execute("""SELECT id, filename, item_name, category, client, version, favorite, last_modified
                           FROM files ORDER BY last_modified DESC""")
        rows = cur.fetchall()
        self.show_in_table(rows)

    def search_files(self):
        keyword = self.search_box.text().strip()
        cur = self.conn.cursor()
        like = f'%{keyword}%'
        if self.showing_favorites:
            cur.execute("""
                SELECT id, filename, item_name, category, client, version, favorite, last_modified 
                FROM files
                WHERE favorite=1 AND (filename LIKE ? OR item_name LIKE ? OR category LIKE ? OR client LIKE ? OR version LIKE ?)
                ORDER BY last_modified DESC
            """, (like, like, like, like, like))
        else:
            cur.execute("""
                SELECT id, filename, item_name, category, client, version, favorite, last_modified 
                FROM files
                WHERE filename LIKE ? OR item_name LIKE ? OR category LIKE ? OR client LIKE ? OR version LIKE ?
                ORDER BY last_modified DESC
            """, (like, like, like, like, like))
        rows = cur.fetchall()
        self.show_in_table(rows)

    def show_in_table(self, rows):
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                # Favorite column as star glyph
                if j == 6:
                    val = "⭐" if val else "✩"
                item = QTableWidgetItem(str(val))
                # Non-editable except we keep hidden ID editable flag off
                if j != 0:
                    item.setFlags(item.flags() ^ Qt.ItemIsEditable)
                self.table.setItem(i, j, item)
        # auto-resize columns to content for better UX
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)

    # ---------------- Open File ----------------
    def open_file(self, row, col):
        try:
            file_id = self.table.item(row, 0).text()
        except Exception:
            return
        cur = self.conn.cursor()
        cur.execute("SELECT filepath FROM files WHERE id=?", (file_id,))
        result = cur.fetchone()
        if result:
            filepath = result[0]
            if os.path.exists(filepath):
                try:
                    os.startfile(filepath)
                except Exception as e:
                    QMessageBox.warning(self, "ผิดพลาด", f"ไม่สามารถเปิดไฟล์:\n{e}")
            else:
                QMessageBox.warning(self, "ไฟล์หาย", "ไม่พบไฟล์ในดิสก์!")

    # ---------------- Context Menu ----------------
    def show_context_menu(self, pos: QPoint):
        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        try:
            file_id = self.table.item(index.row(), 0).text()
        except Exception:
            return
        cur = self.conn.cursor()
        cur.execute("SELECT filepath, item_name, category, client, version, favorite FROM files WHERE id=?", (file_id,))
        result = cur.fetchone()
        if not result:
            return
        filepath, item_name, category, client, version, favorite = result

        menu = QMenu()
        open_file_action = menu.addAction("เปิดไฟล์")
        open_folder_action = menu.addAction("เปิดโฟลเดอร์")
        edit_meta_action = menu.addAction("แก้ไขข้อมูลเมตา")
        toggle_fav_action = menu.addAction("เปลี่ยนสถานะโปรด")
        delete_action = menu.addAction("ลบจากฐานข้อมูล")
        action = menu.exec_(self.table.viewport().mapToGlobal(pos))

        if action == open_file_action:
            if os.path.exists(filepath):
                try:
                    os.startfile(filepath)
                except Exception as e:
                    QMessageBox.warning(self, "ผิดพลาด", f"ไม่สามารถเปิดไฟล์:\n{e}")
            else:
                QMessageBox.warning(self, "ไฟล์หาย", "ไม่พบไฟล์ในดิสก์!")

        elif action == open_folder_action:
            folder = os.path.dirname(filepath)
            if os.path.exists(folder):
                try:
                    os.startfile(folder)
                except Exception as e:
                    QMessageBox.warning(self, "ผิดพลาด", f"ไม่สามารถเปิดโฟลเดอร์:\n{e}")
            else:
                QMessageBox.warning(self, "โฟลเดอร์หาย", "ไม่พบโฟลเดอร์ในดิสก์!")

        elif action == edit_meta_action:
            new_item_name, ok0 = QInputDialog.getText(self, "Edit Item Name", "Item Name:", text=item_name)
            if not ok0:
                new_item_name = item_name
            new_category = self.get_category_input("Edit Category")
            new_client = self.get_client_input("Edit Client")
            new_version, ok1 = QInputDialog.getText(self, "Edit Version", "Version:", text=version)
            if not ok1:
                new_version = version
            cur.execute("UPDATE files SET item_name=?, category=?, client=?, version=? WHERE id=?",
                        (new_item_name, new_category, new_client, new_version, file_id))
            self.conn.commit()
            self.load_files()

        elif action == toggle_fav_action:
            new_val = 0 if favorite else 1
            cur.execute("UPDATE files SET favorite=? WHERE id=?", (new_val, file_id))
            self.conn.commit()
            self.load_files()

        elif action == delete_action:
            reply = QMessageBox.question(self, "ยืนยันการลบ", "คุณแน่ใจหรือไม่ว่าต้องการลบรายการนี้ออกจากฐานข้อมูล?",
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.Yes:
                cur.execute("DELETE FROM files WHERE id=?", (file_id,))
                self.conn.commit()
                self.load_files()

    # ---------------- Drag & Drop ----------------
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if os.path.isfile(path):
                try:
                    self.save_file(path)
                except Exception as e:
                    QMessageBox.warning(self, "ผิดพลาด", f"ไม่สามารถเพิ่ม {path}:\n{e}")
            elif os.path.isdir(path):
                files = [os.path.join(path, f) for f in os.listdir(path)
                         if os.path.isfile(os.path.join(path, f))]
                if files:
                    category = self.get_category_input("หมวดหมู่เริ่มต้นสำหรับโฟลเดอร์")
                    client = self.get_client_input("ลูกค้าเริ่มต้นสำหรับโฟลเดอร์")
                    version, ok = QInputDialog.getText(self, "เวอร์ชันเริ่มต้น", "กรุณาใส่เวอร์ชันเริ่มต้น:")
                    if not ok:
                        version = ""
                    for f in files:
                        try:
                            self.save_file(f, category=category, client=client, version=version)
                        except Exception as e:
                            QMessageBox.warning(self, "ผิดพลาด", f"ไม่สามารถเพิ่ม {f}:\n{e}")

    # ---------------- Favorites Filter ----------------
    def toggle_favorites_view(self):
        self.showing_favorites = not self.showing_favorites
        if self.showing_favorites:
            self.btn_toggle_fav.setText("📋 แสดงทั้งหมด")
        else:
            self.btn_toggle_fav.setText("⭐ แสดงรายการโปรด")
        self.load_files()

    # ---------------- Dark/Light Mode ----------------
    def toggle_mode(self):
        self.dark_mode = not self.dark_mode
        self.apply_stylesheet()

    def apply_stylesheet(self):
        # Simple clean themes for dark and light
        if self.dark_mode:
            self.setStyleSheet("""
                QMainWindow { background-color: #1f2326; color: #e6eef3; }
                QTableWidget { background-color: #2b2f31; color: #e6eef3; gridline-color: #444; }
                QHeaderView::section { background-color: #3a3f41; color: #e6eef3; padding:4px; }
                QPushButton { background-color: #3a3f41; color: #e6eef3; border: 1px solid #555; padding: 6px; }
                QLineEdit { background-color: #232526; color: #e6eef3; padding: 6px; border-radius:4px; }
                QMenu { background-color: #2b2f31; color: #e6eef3; }
            """)
        else:
            self.setStyleSheet("""
                QMainWindow { background-color: #f6f7f9; color: #111; }
                QTableWidget { background-color: #ffffff; color: #111; gridline-color: #ddd; }
                QHeaderView::section { background-color: #eceff1; color: #111; padding:4px; }
                QPushButton { background-color: #f0f0f0; color: #111; border: 1px solid #cfcfcf; padding: 6px; }
                QLineEdit { background-color: #ffffff; color: #111; padding: 6px; border-radius:4px; }
                QMenu { background-color: #ffffff; color: #111; }
            """)
# ---------------- Developer Info ----------------
    def show_developer_info(self):
        msg = QMessageBox(self)
        msg.setWindowTitle("ข้อมูลนักพัฒนา")
        msg.setText("สร้างโดย: อดีตพนักงาน\n\nนาย พัชระ อัลอุมารี\nEmail: Patcharaalumaree@gmail.com\n\nผลงานนี้เป็นผลงานชิ้นสุดท้ายก่อนลาออกจากบริษัท\n''ขอขอบคุณที่ให้โอกาสและสนับสนุนตลอดมา''")
        pixmap = QPixmap("developer.png").scaled(128, 128, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        msg.setIconPixmap(pixmap)
        # Apply dark theme to the developer info dialog
        msg.setStyleSheet("""
            QMessageBox { background-color: #1f2326; color: #e6eef3; font-size: 16px; min-width: 600px; min-height: 400px; }
            QLabel { color: #e6eef3; font-size: 16px; }
        """)
        msg.exec_()

# ---------------- Run App ----------------
if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = AdvancedFileManager()
    win.show()
    sys.exit(app.exec_())

import tkinter as tk
from tkinter import messagebox, ttk
import cv2
from PIL import Image, ImageTk
import threading
from flask import Flask, request
import numpy as np
import requests
from datetime import datetime

app = Flask(__name__)
# TOKEN CỦA BẠN
API_TOKEN = '39e12b8499fafec12ac9ecda39a90259161a0657'


class ParkingSystem:
    def __init__(self, root):
        self.root = root
        self.root.title("Hệ thống Quản lý Bãi xe Tự động")
        self.root.geometry("1400x650")

        # Database tạm thời để lưu xe đang trong bãi: { UID: "BIEN_SO" }
        self.parking_db = {}

        # --- Khung giao diện ---
        self.camera_frame = tk.Frame(self.root)
        self.camera_frame.pack(side=tk.LEFT, padx=10, pady=10)

        self.vid_in = tk.Label(self.camera_frame, bg="black", width=480, height=360)
        self.vid_in.grid(row=0, column=0, padx=5)

        self.vid_out = tk.Label(self.camera_frame, bg="black", width=480, height=360)
        self.vid_out.grid(row=0, column=1, padx=5)

        self.history_frame = tk.LabelFrame(self.root, text="Lịch sử xe vào ra", font=("Arial", 10, "bold"))
        self.history_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        columns = ("uid", "plate", "time", "direction", "status")
        self.tree = ttk.Treeview(self.history_frame, columns=columns, show="headings")
        self.tree.heading("uid", text="Mã Thẻ")
        self.tree.heading("plate", text="Biển số")
        self.tree.heading("time", text="Thời gian")
        self.tree.heading("direction", text="Cổng")
        self.tree.heading("status", text="Trạng thái")
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.last_frame_in = None
        self.last_frame_out = None

    def update_frame(self, direction, frame):
        img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(img)
        imgtk = ImageTk.PhotoImage(image=img)
        if direction == "VAO":
            self.vid_in.imgtk = imgtk
            self.vid_in.configure(image=imgtk)
            self.last_frame_in = frame
        else:
            self.vid_out.imgtk = imgtk
            self.vid_out.configure(image=imgtk)
            self.last_frame_out = frame

    def auto_capture_rfid(self, uid, direction):
        target_frame = self.last_frame_in if direction == "VAO" else self.last_frame_out
        if target_frame is not None:
            threading.Thread(target=self.process_logic, args=(uid, target_frame, direction)).start()
        else:
            print(f"Lỗi: Cổng {direction} chưa có hình ảnh từ camera!")

    def process_logic(self, uid, frame, direction):
        print(f"--- Đang xử lý thẻ {uid} tại cổng {direction}... ---")
        _, img_encoded = cv2.imencode('.jpg', frame)
        img_bytes = img_encoded.tobytes()

        try:
            response = requests.post(
                'https://api.platerecognizer.com/v1/plate-reader/',
                data=dict(regions=['vn']),
                files=dict(upload=img_bytes),
                headers={'Authorization': f'Token {API_TOKEN}'}
            )
            result = response.json()

            if response.status_code in [200, 201] and result.get('results'):
                current_plate = result['results'][0]['plate'].upper()
                self.handle_matching(uid, current_plate, direction)
            else:
                self.root.after(0, lambda: messagebox.showwarning("Lỗi", "Không nhận diện được biển số!"))
        except Exception as e:
            print(f"Lỗi API: {e}")

    def handle_matching(self, uid, plate, direction):
        now = datetime.now().strftime("%H:%M:%S")
        status = ""

        if direction == "VAO":
            self.parking_db[uid] = plate
            status = "Đã vào bãi"
            self.root.after(0, lambda: messagebox.showinfo("XE VÀO", f"Thẻ: {uid}\nBiển: {plate}"))
        else:
            old_plate = self.parking_db.get(uid)
            if old_plate:
                if old_plate == plate:
                    status = "Khớp - Mời ra"
                    del self.parking_db[uid]
                    self.root.after(0, lambda: messagebox.showinfo("HỢP LỆ", f"Biển số khớp: {plate}\nHẹn gặp lại!"))
                else:
                    status = "SAI BIỂN SỐ"
                    self.root.after(0, lambda: messagebox.showerror("CẢNH BÁO", f"Vào: {old_plate}\nRa: {plate}"))
            else:
                status = "Thẻ chưa vào"
                self.root.after(0, lambda: messagebox.showwarning("Lỗi", "Thẻ này chưa quét lúc vào!"))

        self.root.after(0, lambda: self.tree.insert("", 0, values=(uid, plate, now, direction, status)))


# --- PHẦN KHỞI CHẠY (QUAN TRỌNG: PHẢI ĐÚNG THỨ TỰ) ---
if __name__ == "__main__":
    # 1. Tạo root trước
    root = tk.Tk()

    # 2. Khởi tạo class ParkingSystem với biến root vừa tạo
    parking_app = ParkingSystem(root)


    # 3. Cấu hình các Route của Flask
    @app.route('/rfid', methods=['POST'])
    def rfid_signal():
        uid = request.form.get('uid')
        direction = request.form.get('direction')
        if uid and direction:
            parking_app.auto_capture_rfid(uid, direction)
        return "OK"


    @app.route('/stream', methods=['POST'])
    def stream():
        direction = request.form.get('direction')
        file = request.files['image'].read()
        nparr = np.frombuffer(file, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if frame is not None:
            parking_app.update_frame(direction, frame)
        return "OK"


    def run_server():
        # Dùng threaded=True để Flask không chặn các request khác
        app.run(host='0.0.0.0', port=5000, threaded=True)


    # 4. Chạy Flask Server trong một luồng riêng
    threading.Thread(target=run_server, daemon=True).start()

    # 5. Bắt đầu vòng lặp giao diện Tkinter
    root.mainloop()
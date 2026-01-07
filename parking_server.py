# -*- coding: utf-8 -*-
import cv2
import requests
import time
import threading

# CAU HINH
PC_IP = "192.168.1.12" 
URL = f"http://{PC_IP}:5000/stream"

def camera_thread(index, label):
    # Su dung CAP_V4L2 de toi uu tren Linux
    cap = cv2.VideoCapture(index, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 480)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
    # Thiet lap MJPG de truyen luong muot hon
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
    
    while True:
        ret, frame = cap.read()
        if ret:
            # Nen anh chat luong 40% de giam lag
            _, img_encoded = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 40])
            try:
                # Gui anh len PC
                requests.post(URL, 
                              files={"image": img_encoded.tobytes()}, 
                              data={"direction": label},
                              timeout=0.1)
            except:
                pass
        time.sleep(0.01) # Tao luong ~30fps

print("Dang khoi chay 2 camera...")
# Chay song song 2 luong
threading.Thread(target=camera_thread, args=(0, "VAO"), daemon=True).start()
threading.Thread(target=camera_thread, args=(2, "RA"), daemon=True).start()

try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("Dung he thong.")
import flet as ft
import cv2
import face_recognition
import pickle
import pandas as pd
import numpy as np
import json
import random
import winsound
import pyttsx3
import threading
import os
import time
import requests
import base64
from datetime import datetime
from geopy.distance import geodesic

# --- CONFIG ---
OFFICE_LAT = 28.5830
OFFICE_LON = 77.3160  
GEOFENCE_RADIUS = 200
VIOLATIONS_FILE = "attendance/violations.csv"
ATTENDANCE_FILE = "attendance/attendance.csv"
USER_DB_FILE = "attendance/user_database.json"

for d in ["attendance", "dataset", "encodings"]:
    if not os.path.exists(d): os.makedirs(d)

class State:
    def __init__(self):
        self.mode = "MONITORING"
        self.last_shame = time.time()
        self.user_db = self.load_db()

    def load_db(self):
        if os.path.exists(USER_DB_FILE):
            with open(USER_DB_FILE, 'r') as f: return json.load(f)
        return {}

    def save_db(self):
        with open(USER_DB_FILE, 'w') as f: json.dump(self.user_db, f, indent=4)

app_state = State()
engine_lock = threading.Lock()

def speak(text):
    def run_voice():
        with engine_lock:
            try:
                e = pyttsx3.init()
                e.setProperty('rate', 150)
                e.say(text)
                e.runAndWait()
            except: pass
    threading.Thread(target=run_voice, daemon=True).start()

def get_loc():
    try:
        r = requests.get('https://ipapi.co/json/', timeout=3).json()
        return r['latitude'], r['longitude']
    except: return OFFICE_LAT, OFFICE_LON

def log_v(name):
    now = datetime.now()
    df = pd.DataFrame([{'Name': name, 'Date': now.strftime("%Y-%m-%d"), 'Time': now.strftime("%I:%M:%S %p"), 'Timestamp': time.time()}])
    df.to_csv(VIOLATIONS_FILE, mode='a', header=not os.path.exists(VIOLATIONS_FILE), index=False)

def main(page: ft.Page):
    page.title = "WAFI MEDIA ATTENDANCE"
    page.theme_mode = "dark"
    page.bgcolor = "#121212"
    page.window_width = 1100
    page.window_height = 750
    page.auto_scroll = False

    # UI Refs
    img = ft.Image(src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=", width=640, height=480, fit="contain")
    status = ft.Text("READY", color="cyan", size=20, weight="bold")
    log_list = ft.ListView(expand=True, spacing=5)

    known_encs, known_names = [], []
    def load_faces():
        nonlocal known_encs, known_names
        known_encs, known_names = [], []
        if os.path.exists("encodings/"):
            for f in os.listdir("encodings/"):
                if f.endswith(".pkl"):
                    with open(f"encodings/{f}", 'rb') as pk:
                        known_encs.append(pickle.load(pk))
                        known_names.append("_".join(f[:-4].split('_')[:-1]))
    load_faces()

    def refresh():
        if os.path.exists(ATTENDANCE_FILE):
            try:
                df = pd.read_csv(ATTENDANCE_FILE).tail(8).iloc[::-1]
                log_list.controls = [ft.Text(f"✅ {r['In_Time']} - {str(r['Name']).split('_')[0]}", size=12, color="greenaccent") for _, r in df.iterrows()]
                page.update()
            except: pass

    def handle_match(name):
        now = datetime.now()
        date = now.strftime("%Y-%m-%d")
        mode = app_state.mode
        
        if mode == "CHECK_IN":
            status.value = "LOCATING..."
            page.update()
            lat, lon = get_loc()
            if geodesic((lat,lon), (OFFICE_LAT, OFFICE_LON)).meters > GEOFENCE_RADIUS:
                log_v(name); speak(f"Access Denied {name.split('_')[0]}. Outside radius."); winsound.Beep(400, 1500)
                status.value = "BLOCKED: OUTSIDE OFFICE"; status.color = "red"
                app_state.mode = "MONITORING"
                page.update(); return

        # Log Attendance
        if not os.path.exists(ATTENDANCE_FILE):
            pd.DataFrame(columns=['Name', 'Date', 'In_Time', 'Out_Time', 'Status']).to_csv(ATTENDANCE_FILE, index=False)
        df = pd.read_csv(ATTENDANCE_FILE)
        mask = (df['Name'] == name) & (df['Date'] == date)
        
        if mode == "CHECK_IN" and df[mask].empty:
            new = pd.DataFrame({'Name':[name], 'Date':[date], 'In_Time':[now.strftime("%I:%M %p")], 'Out_Time':[""], 'Status':["On Time" if now.hour < 10 else "Late"]})
            pd.concat([df, new]).to_csv(ATTENDANCE_FILE, index=False); speak(f"Welcome {name.split('_')[0]}"); winsound.Beep(1000, 300)
        elif mode == "CHECK_OUT" and not df[mask].empty:
            idx = df[mask].index[0]; df.at[idx, 'Out_Time'] = now.strftime("%I:%M %p"); df.to_csv(ATTENDANCE_FILE, index=False); speak(f"Bye {name.split('_')[0]}!")

        app_state.mode = "MONITORING"; status.value = "DONE!"; status.color = "cyan"
        refresh(); page.update()

    def set_mode(m, txt, clr):
        app_state.mode = m; status.value = txt; status.color = clr; page.update()

    # Layout
    page.add(
        ft.Row([
            ft.Container(img, border=ft.border.all(2, "white10"), border_radius=10, bgcolor="black"),
            ft.Container(
                content=ft.Column([
                    ft.Text("WAFI MEDIA", size=30, weight="bold", color="tealaccent"),
                    status,
                    ft.Divider(),
                    ft.ElevatedButton("CHECK IN", on_click=lambda _: set_mode("CHECK_IN", "SCANNING IN...", "green"), width=250, bgcolor="green", color="white"),
                    ft.ElevatedButton("CHECK OUT", on_click=lambda _: set_mode("CHECK_OUT", "SCANNING OUT...", "red"), width=250, bgcolor="red", color="white"),
                    ft.Text("LOGS:", size=12, color="white30"),
                    ft.Container(log_list, height=250, bgcolor="#1f1f1f", padding=10, border_radius=5)
                ], horizontal_alignment="center", spacing=20),
                width=350, padding=20
            )
        ], alignment="center")
    )

    def cam_loop():
        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        while True:
            ret, frame = cap.read()
            if not ret: break
            
            # --- LAG PREVENTION: SMALLER FRAME FOR UI ---
            frame_small = cv2.resize(frame, (400, 300)) # Smaller is 5x faster
            rgb = np.ascontiguousarray(frame_small[:, :, ::-1], dtype=np.uint8)
            
            if app_state.mode != "MONITORING":
                # Only run heavy face detection every few frames or at half-half res
                locs = face_recognition.face_locations(cv2.resize(rgb, (0,0), fx=0.5, fy=0.5))
                for (t, r, b, l) in locs:
                    t*=2; r*=2; b*=2; l*=2
                    cv2.rectangle(frame_small, (l, t), (r, b), (0, 255, 170), 2)
                    if known_encs:
                        enc = face_recognition.face_encodings(rgb, [(t, r, b, l)])[0]
                        matches = face_recognition.compare_faces(known_encs, enc, 0.5)
                        if any(matches):
                             handle_match(known_names[np.argmin(face_recognition.face_distance(known_encs, enc))])

            # --- LAG PREVENTION: LOW QUALITY TRANSCODE ---
            _, buf = cv2.imencode(".jpg", frame_small, [cv2.IMWRITE_JPEG_QUALITY, 40])
            img.src = f"data:image/jpeg;base64,{base64.b64encode(buf).decode()}"
            img.update() 
            time.sleep(0.06) # Throttled to ~15 FPS

    def shame():
        while True:
            if os.path.exists(VIOLATIONS_FILE):
                try:
                    v = pd.read_csv(VIOLATIONS_FILE).iloc[-1]
                    if v['Timestamp'] > app_state.last_shame:
                        speak(f"ALERT! {str(v['Name']).split('_')[0]} is home!"); winsound.Beep(400, 800)
                        app_state.last_shame = v['Timestamp']
                except: pass
            time.sleep(4)

    threading.Thread(target=cam_loop, daemon=True).start()
    threading.Thread(target=shame, daemon=True).start()
    refresh()

ft.run(main)

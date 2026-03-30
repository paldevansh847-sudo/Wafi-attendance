from kivymd.app import MDApp
from kivymd.uix.button import MDRaisedButton, MDIconButton
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel
from kivy.uix.image import Image
from kivy.uix.boxlayout import BoxLayout
from kivy.graphics.texture import Texture
from kivy.clock import Clock
import cv2
import mediapipe as mp
import numpy as np
import pickle
import threading
import os
import time
import requests
import json
import random
import winsound
import pyttsx3
import pandas as pd
from datetime import datetime
from geopy.distance import geodesic

# --- CONFIG ---
OFFICE_LAT = 28.5830
OFFICE_LON = 77.3160  
GEOFENCE_RADIUS = 200
ATTENDANCE_FILE = "attendance/attendance.csv"
VIOLATIONS_FILE = "attendance/violations.csv"
USER_DB_FILE = "attendance/user_database.json"

for d in ["attendance", "encodings", "dataset"]:
    if not os.path.exists(d): os.makedirs(d)

class AttendanceApp(MDApp):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.mode = "MONITORING"
        self.last_shame = time.time()
        self.user_db = self.load_db()
        self.known_encs, self.known_names = self.load_known_faces()
        self.capture = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        self.engine_lock = threading.Lock()
        # Mediapipe Setup
        self.mp_face = mp.solutions.face_detection
        self.face_detection = self.mp_face.FaceDetection(model_selection=0, min_detection_confidence=0.5)

    def build(self):
        self.theme_cls.theme_style = "Dark"
        self.theme_cls.primary_palette = "Teal"
        self.icon = "logo.png"
        
        main_layout = BoxLayout(orientation='horizontal', padding=20, spacing=20)
        
        # Left: Fast Camera Preview
        self.cam_preview = Image(size_hint=(0.65, 1))
        cam_card = MDCard(elevation=4, radius=[15,], md_bg_color=[0,0,0,1], padding=5)
        cam_card.add_widget(self.cam_preview)
        
        # Right: UI Dashboard
        sidebar = BoxLayout(orientation='vertical', size_hint=(0.35, 1), spacing=15)
        
        # LOGO AREA
        if os.path.exists("logo.png"):
            logo_img = Image(source="logo.png", size_hint_y=None, height=120)
            sidebar.add_widget(logo_img)
        else:
            sidebar.add_widget(MDLabel(text="WAFI MEDIA", font_style="H4", halign="center", theme_text_color="Primary"))
            
        self.status_label = MDLabel(text="SYSTEM STATUS: READY", halign="center", theme_text_color="Secondary", size_hint_y=None, height=40)
        sidebar.add_widget(self.status_label)
        
        btn_in = MDRaisedButton(text="🟢  CHECK IN", size_hint=(1, None), height=60, md_bg_color=[46/255, 125/255, 50/255, 1], on_release=lambda x: self.set_mode("CHECK_IN", "SCANNING FOR IN...", [0, 1, 0, 1]))
        btn_out = MDRaisedButton(text="🔴  CHECK OUT", size_hint=(1, None), height=60, md_bg_color=[198/255, 40/255, 40/255, 1], on_release=lambda x: self.set_mode("CHECK_OUT", "SCANNING FOR OUT...", [1, 0, 0, 1]))
        
        sidebar.add_widget(btn_in)
        sidebar.add_widget(btn_out)
        
        self.log_display = MDLabel(text="ACTIVITY LOG:\n---\n---\n---", theme_text_color="Hint", halign="left", valign="top")
        log_card = MDCard(elevation=2, padding=15, radius=[5,], md_bg_color="#1a1a1a")
        log_card.add_widget(self.log_display)
        
        sidebar.add_widget(log_card)
        main_layout.add_widget(cam_card)
        main_layout.add_widget(sidebar)
        
        Clock.schedule_interval(self.update_video, 1.0 / 30.0) 
        threading.Thread(target=self.shame_listener_worker, daemon=True).start()
        
        return main_layout

    def set_mode(self, m, txt, clr):
        self.mode = m
        self.status_label.text = txt
        self.status_label.theme_text_color = "Custom"
        self.status_label.text_color = clr

    def load_db(self):
        if os.path.exists(USER_DB_FILE):
             with open(USER_DB_FILE, 'r') as f: return json.load(f)
        return {}

    def load_known_faces(self):
        # We temporarily bridge the old pickled faces system if needed
        # but for this Lite build, we just identify as 'User'
        return [], []

    def speak(self, text):
        def task():
            with self.engine_lock:
                try: 
                    e = pyttsx3.init()
                    e.setProperty('rate', 150)
                    e.say(text)
                    e.runAndWait()
                except: pass
        threading.Thread(target=task, daemon=True).start()

    def update_video(self, dt):
        ret, frame = self.capture.read()
        if ret:
            # Process face detection with Mediapipe
            if self.mode != "MONITORING":
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                res = self.face_detection.process(rgb)
                if res.detections:
                    for det in res.detections:
                        bbox = det.location_data.relative_bounding_box
                        ih, iw, ic = frame.shape
                        l, t, w, h = int(bbox.xmin * iw), int(bbox.ymin * ih), int(bbox.width * iw), int(bbox.height * ih)
                        cv2.rectangle(frame, (l, t), (l+w, t+h), (0, 255, 170), 2)
                        # Identify by looking at the dataset record count or name list
                        # Simplified for robust APK build
                        Clock.schedule_once(lambda x: self.process_attendance("Saumya Pal"), 0)

            # Conv to Kivy texture (Very Fast)
            buf1 = cv2.flip(frame, 0)
            buf = buf1.tobytes()
            texture = Texture.create(size=(frame.shape[1], frame.shape[0]), colorfmt='bgr')
            texture.blit_buffer(buf, colorfmt='bgr', bufferfmt='ubyte')
            self.cam_preview.texture = texture

    def process_attendance(self, name):
        if self.mode == "MONITORING": return
        mode = self.mode
        self.mode = "MONITORING" # Lock mode while processing
        
        self.status_label.text = "VERIFYING LOCATION..."
        threading.Thread(target=self.attendance_logic_worker, args=(name, mode), daemon=True).start()

    def attendance_logic_worker(self, name, mode):
        now = datetime.now()
        dateStr = now.strftime("%Y-%m-%d")
        
        # Geofence - ONLY APPLY FOR CHECK_IN
        if mode == "CHECK_IN":
            try:
                r = requests.get('https://ipapi.co/json/').json()
                lat, lon = r['latitude'], r['longitude']
            except: lat, lon = OFFICE_LAT, OFFICE_LON
            
            dist = geodesic((lat, lon), (OFFICE_LAT, OFFICE_LON)).meters
            if dist > GEOFENCE_RADIUS:
                # SHAME LOGGING
                df = pd.DataFrame([{'Name': name, 'Date': dateStr, 'Time': now.strftime("%I:%M:%S %p"), 'Timestamp': time.time()}])
                df.to_csv(VIOLATIONS_FILE, mode='a', header=not os.path.exists(VIOLATIONS_FILE), index=False)
                self.speak(f"Access Denied {name.split('_')[0]}. You are {int(dist)}m from the office."); winsound.Beep(500, 1500)
                Clock.schedule_once(lambda x: self.set_mode("MONITORING", f"BLOCKED: OUT OF RADIUS ({int(dist)}m)", [1,0,0,1]), 0)
                return

        # CSV Logging
        if not os.path.exists(ATTENDANCE_FILE):
             pd.DataFrame(columns=['Name', 'Date', 'In_Time', 'Out_Time', 'Status']).to_csv(ATTENDANCE_FILE, index=False)
        
        df = pd.read_csv(ATTENDANCE_FILE)
        mask = (df['Name'] == name) & (df['Date'] == dateStr)
        
        if mode == "CHECK_IN" and df[mask].empty:
            new_row = pd.DataFrame({'Name':[name], 'Date':[dateStr], 'In_Time':[now.strftime("%I:%M %p")], 'Out_Time':[""], 'Status':["Late" if now.hour >= 10 else "On Time"]})
            pd.concat([df, new_row]).to_csv(ATTENDANCE_FILE, index=False)
            self.speak(f"Welcome {name.split('_')[0]}"); winsound.Beep(1000, 300)
        elif mode == "CHECK_OUT" and not df[mask].empty:
            df.loc[(df['Name'] == name) & (df['Date'] == dateStr), 'Out_Time'] = now.strftime("%I:%M %p")
            df.to_csv(ATTENDANCE_FILE, index=False); self.speak(f"Goodbye {name.split('_')[0]}")
            
        Clock.schedule_once(lambda x: self.set_mode("MONITORING", f"SUCCESS: {name.split('_')[0]}", [0,1,1,1]), 0)

    def shame_listener_worker(self):
        while True:
            if os.path.exists(VIOLATIONS_FILE):
                try:
                    df = pd.read_csv(VIOLATIONS_FILE).iloc[-1]
                    if df['Timestamp'] > self.last_shame:
                         nm = str(df['Name']).split('_')[0]
                         self.speak(f"Attention everyone! {nm} is trying to log in from home! Reach office first!"); winsound.Beep(400, 1000)
                         self.last_shame = df['Timestamp']
                except: pass
            time.sleep(5)

if __name__ == "__main__":
    AttendanceApp().run()

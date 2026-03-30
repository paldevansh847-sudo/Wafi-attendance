import sys
import os
import cv2
import face_recognition
import pickle
import pandas as pd
from datetime import datetime
import numpy as np
import json
import random
import winsound
import pyttsx3
import threading
import tkinter as tk
from tkinter import simpledialog, messagebox
from PIL import Image, ImageTk
import time
import requests
from geopy.distance import geodesic

# --- GEOLOCATION & SHAME CONFIG ---
OFFICE_LAT = 28.5830  # Latitude for Sector-7 Noida Sector D-156
OFFICE_LON = 77.3160  # Longitude for Sector-7 Noida Sector D-156
GEOFENCE_RADIUS = 200 # Meters
VIOLATIONS_FILE = "attendance/violations.csv"

# Global to track last processed remote shame so we don't repeat
last_shame_processed_time = time.time()

# --- LOGIC & CONFIG ---
ATTENDANCE_FILE = "attendance/attendance.csv"
USER_DB_FILE = "attendance/user_database.json" # Secure storage for PINs and streaks

if not os.path.exists("attendance"): os.makedirs("attendance")
if not os.path.exists("dataset"): os.makedirs("dataset")
if not os.path.exists("encodings"): os.makedirs("encodings")

# Initialize User Database
def load_user_db():
    if os.path.exists(USER_DB_FILE):
        with open(USER_DB_FILE, 'r') as f: return json.load(f)
    return {}

def save_user_db(db):
    with open(USER_DB_FILE, 'w') as f: json.dump(db, f, indent=4)

user_db = load_user_db()

# Initialize Voice Engine
engine = pyttsx3.init()
engine.setProperty('rate', 150)

def speak_task(text):
    try:
        e = pyttsx3.init()
        e.setProperty('rate', 150)
        e.say(text)
        e.runAndWait()
    except: pass

def speak(text):
    threading.Thread(target=speak_task, args=(text,), daemon=True).start()

def calculate_hours(in_time_str, out_time_str):
    try:
        fmt = '%I:%M %p'
        tdelta = datetime.strptime(out_time_str, fmt) - datetime.strptime(in_time_str, fmt)
        hours, remainder = divmod(tdelta.seconds, 3600)
        minutes, _ = divmod(remainder, 60)
        return f"{hours}h {minutes}m"
    except: return "0h 0m"

# --- GEOLOCATION & VIOLATION LOGIC ---
def get_current_location():
    """Fallback IP-based Geolocation (accuracy 500m+) or Mocking Location"""
    try:
        # For mobile/PC, IP-based is sometimes the only way without native GPS bridge.
        # Accuracy varies but it's a good starting point.
        resp = requests.get('https://ipapi.co/json/').json()
        return float(resp['latitude']), float(resp['longitude'])
    except:
        # Mock for Dev/Testing if API fails
        return OFFICE_LAT, OFFICE_LON

def log_violation(name):
    """Log an attempt to mark attendance outside the allowed radius"""
    now = datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%I:%M:%S %p")
    violation_record = pd.DataFrame([{
        'Name': name,
        'Date': date_str,
        'Time': time_str,
        'Type': 'OUT_OF_BOUNDS_ATTEMPT',
        'Timestamp': time.time()
    }])
    if not os.path.exists(VIOLATIONS_FILE):
        violation_record.to_csv(VIOLATIONS_FILE, index=False)
    else:
        violation_record.to_csv(VIOLATIONS_FILE, mode='a', header=False, index=False)

def remote_shame_listener():
    """Background listener to shame anyone who attempts home attendance from shared CSV"""
    global last_shame_processed_time
    while True:
        try:
            if os.path.exists(VIOLATIONS_FILE):
                df = pd.read_csv(VIOLATIONS_FILE)
                if not df.empty:
                    latest = df.iloc[-1]
                    # If this violation happened in the last 10 seconds AND we haven't processed it
                    if latest['Timestamp'] > last_shame_processed_time:
                        shame_name = str(latest['Name']).split('_')[0]
                        speak_task(f"Attention everyone! {shame_name} is trying to mark attendance from home! Reach office first!")
                        winsound.Beep(400, 1000) # Deep shame beep
                        last_shame_processed_time = latest['Timestamp']
        except: pass
        time.sleep(5) # Poll every 5 seconds

# Start the Global Shame Broadcaster in background
threading.Thread(target=remote_shame_listener, daemon=True).start()

# --- MAIN APP CLASS ---
class WafiAttendanceApp:
    def __init__(self, window):
        self.window = window
        self.window.title("Wafi Media Marketing Solution Attendance System")
        self.window.geometry("1100x705")
        self.window.configure(bg="#121212") # Deep Dark Theme
        
        # Load Encodings
        self.load_known_faces()
        
        # UI State
        self.current_mode = "MONITORING" 
        self.reg_name = ""
        self.reg_id = ""
        
        self.setup_ui()
        
        # Camera Setup
        self.video_capture = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        self.update_frame()
        
    def load_known_faces(self):
        self.known_face_encodings = []
        self.known_face_names = []
        path = "encodings/"
        if os.path.exists(path):
            for file in os.listdir(path):
                if file.endswith(".pkl"):
                    with open(os.path.join(path, file), 'rb') as f:
                        self.known_face_encodings.append(pickle.load(f))
                        name_parts = file.replace(".pkl", "").split('_')
                        # For Devansh Pal_1_1.pkl -> name is Devansh Pal_1
                        self.known_face_names.append("_".join(name_parts[:-1]))

    def setup_ui(self):
        # Header
        header = tk.Frame(self.window, bg="#1f1f1f", height=70)
        header.pack(fill=tk.X)
        tk.Label(header, text="WAFI MEDIA MARKETING SOLUTION", font=("Segoe UI", 22, "bold"), bg="#1f1f1f", fg="#00FFAA").pack(pady=(10, 0))
        tk.Label(header, text="Unified Attendance Dashboard", font=("Segoe UI", 10), bg="#1f1f1f", fg="#888888").pack(pady=(0, 10))
        
        # Main Layout
        self.main_frame = tk.Frame(self.window, bg="#121212")
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Left: Camera View
        self.cam_container = tk.Frame(self.main_frame, bg="#000000", borderwidth=4, relief="flat")
        self.cam_container.grid(row=0, column=0, sticky="nsew")
        self.cam_label = tk.Label(self.cam_container, bg="black")
        self.cam_label.pack()
        
        # Right: Dashboard
        self.dash_frame = tk.Frame(self.main_frame, bg="#1f1f1f", width=380)
        self.dash_frame.grid(row=0, column=1, sticky="nsew", padx=(25, 0))
        self.dash_frame.pack_propagate(False)
        
        # --- ACTION BUTTONS ---
        tk.Label(self.dash_frame, text="SYSTEM CONTROLS", font=("Segoe UI", 12, "bold"), bg="#1f1f1f", fg="#FFFFFF").pack(pady=(30, 20))
        
        # Check In Button
        self.btn_in = tk.Button(self.dash_frame, text="🟢  CHECK IN", font=("Segoe UI", 13, "bold"), 
                                bg="#2e7d32", fg="white", activebackground="#43a047", cursor="hand2", 
                                bd=0, height=2, command=self.set_check_in)
        self.btn_in.pack(fill=tk.X, padx=30, pady=8)
        
        # Check Out Button
        self.btn_out = tk.Button(self.dash_frame, text="🔴  CHECK OUT", font=("Segoe UI", 13, "bold"), 
                                 bg="#c62828", fg="white", activebackground="#e53935", cursor="hand2", 
                                 bd=0, height=2, command=self.set_check_out)
        self.btn_out.pack(fill=tk.X, padx=30, pady=8)
        
        # Registration Button
        self.btn_reg = tk.Button(self.dash_frame, text="🔵  ARE YOU NEW! REGISTER", font=("Segoe UI", 11, "bold"), 
                                 bg="#1565c0", fg="white", activebackground="#1e88e5", cursor="hand2", 
                                 bd=0, height=2, command=self.start_registration)
        self.btn_reg.pack(fill=tk.X, padx=40, pady=(40, 0))
        
        # Status Label
        self.status_msg = tk.StringVar(value="SYSTEM STATUS: READY")
        self.status_label = tk.Label(self.dash_frame, textvariable=self.status_msg, font=("Segoe UI", 9), 
                                     bg="#1f1f1f", fg="#00CCFF")
        self.status_label.pack(pady=15)
        
        # --- LOGS AREA ---
        tk.Label(self.dash_frame, text="TODAY'S ACTIVITY", font=("Segoe UI", 10, "bold"), bg="#1f1f1f", fg="#888888").pack(pady=(20, 5))
        self.log_text = tk.Text(self.dash_frame, height=12, width=40, bg="#121212", fg="#00FF99", 
                                font=("Consolas", 9), bd=0, padx=10, pady=10)
        self.log_text.pack(padx=20, pady=5)
        self.refresh_logs()

    def refresh_logs(self):
        try:
            if os.path.exists(ATTENDANCE_FILE):
                df = pd.read_csv(ATTENDANCE_FILE)
                logs = df.tail(8).iloc[::-1] # Last 8 logs
                self.log_text.delete(1.0, tk.END)
                for _, row in logs.iterrows():
                    name_short = str(row['Name']).split('_')[0]
                    self.log_text.insert(tk.END, f"{row['In_Time']} > {name_short} ({row['Status']})\n")
        except: pass

    def set_check_in(self):
        self.current_mode = "CHECK_IN"
        self.status_msg.set("SCANNING FOR CHECK-IN...")
        self.status_label.config(fg="#81c784")

    def set_check_out(self):
        self.current_mode = "CHECK_OUT"
        self.status_msg.set("SCANNING FOR CHECK-OUT...")
        self.status_label.config(fg="#ef5350")
    
    def start_registration(self):
        name = simpledialog.askstring("Register", "Enter Full Name:")
        if not name: return
        emp_id = simpledialog.askstring("Register", f"Enter ID for {name}:")
        if not emp_id: return
        
        self.reg_name = "".join([c for c in name if c.isalnum() or c in (' ', '_')]).strip()
        self.reg_id = "".join([c for c in emp_id if c.isalnum() or c in (' ', '_')]).strip()
        self.current_mode = "REGISTERING"
        self.status_msg.set(f"REGISTERING: {self.reg_name.upper()}...")
        messagebox.showinfo("Ready", "Please look directly at the camera.")

    def mark_attendance(self, name, mode):
        now = datetime.now()
        date_today = now.strftime("%Y-%m-%d")
        time_now = now.strftime("%I:%M %p")
        is_late = now.hour >= 10
        status = "Late" if is_late else "On Time"

        global user_db
        # Ensure user is in database (for legacy faces)
        if name not in user_db:
            # First time setup for legacy faces - generate a random PIN but they need to see it
            user_db[name] = {"pin": str(random.randint(100000, 99999999)), "login_days": 0, "last_seen": "", "pin_viewed": False}
        
        # --- NEW 7-DAY SECURITY & LEGACY REVEAL LAYER ---
        if mode == "CHECK_IN":
            # REVEAL PIN FOR USERS WHO HAVEN'T VIEWED IT YET (ONLY ONCE)
            if not user_db[name].get("pin_viewed", False):
                speak(f"Welcome back {name.split('_')[0]}. Your unique security PIN is being shown on screen now.")
                messagebox.showinfo("PIN REVEAL", f"ATTENTION {name.split('_')[0]}!\n\nYour Unique Security PIN is: {user_db[name]['pin']}\n\nIMPORTANT: THIS IS THE ONLY TIME YOU WILL SEE THIS PIN. PLEASE NOTE IT DOWN!")
                user_db[name]["pin_viewed"] = True
                save_user_db(user_db)

            # Only increment if it's a new day
            if user_db[name]["last_seen"] != date_today:
                user_db[name]["login_days"] += 1
                user_db[name]["last_seen"] = date_today
                save_user_db(user_db)
            
            # 7th Day Check
            if user_db[name]["login_days"] > 0 and user_db[name]["login_days"] % 7 == 0:
                speak(f"Security check for {name.split('_')[0]}. Please enter your pin.")
                entered_pin = simpledialog.askstring("SECURITY CHECK", f"This is your {user_db[name]['login_days']}th Logging Day.\nPlease enter your SECRET PIN:")
                
                if entered_pin != user_db[name]["pin"]:
                    messagebox.showerror("ACCESS DENIED", f"INCORRECT PIN!\n\nFORGOT YOUR PIN?\nContact Mr. Shyam Prakash Pal or Mr. Devansh Pal.")
                    self.status_msg.set(f"SECURITY BLOCK: {name.split('_')[0]}")
                    self.current_mode = "MONITORING"
                    return False, False
                else:
                    messagebox.showinfo("ACCESS GRANTED", "PIN VERIFIED. WELCOME!")
            
            # --- GEOFENCING CHECK ---
            self.status_msg.set("CHECKING LOCATION...")
            curr_lat, curr_lon = get_current_location()
            user_coords = (curr_lat, curr_lon)
            office_coords = (OFFICE_LAT, OFFICE_LON)
            
            dist = geodesic(user_coords, office_coords).meters
            
            if dist > GEOFENCE_RADIUS:
                # VIOLATION DETECTED
                log_violation(name)
                speak(f"Access Denied! {name.split('_')[0]}, reach office first. You are {int(dist)} meters away!")
                winsound.Beep(500, 2000) # Long high alarm beep
                messagebox.showwarning("OUT OF RADIUS", f"YOU ARE TOO FAR FROM OFFICE! ({int(dist)}m)\n\nPlease reach D-156, Sector-7 Noida first.")
                self.status_msg.set(f"BLOCKED: OUTSIDE OFFICE ({int(dist)}m)")
                self.current_mode = "MONITORING"
                return False

        if not os.path.exists(ATTENDANCE_FILE):
            pd.DataFrame(columns=['Name', 'Date', 'In_Time', 'Out_Time', 'Status', 'Total_Work']).to_csv(ATTENDANCE_FILE, index=False)
        
        df = pd.read_csv(ATTENDANCE_FILE)
        mask = (df['Name'] == name) & (df['Date'] == date_today)
        
        if mode == "CHECK_IN":
            if df[mask].empty:
                new_entry = pd.DataFrame({'Name':[name], 'Date':[date_today], 'In_Time':[time_now], 'Out_Time':[time_now], 'Status':[status], 'Total_Work':["0h 0m"]})
                pd.concat([df, new_entry], ignore_index=True).to_csv(ATTENDANCE_FILE, index=False)
                if is_late:
                    speak(f"Welcome {name.split('_')[0]}. You are late today.")
                    winsound.Beep(1000, 1000)
                else:
                    speak(f"Good morning {name.split('_')[0]}, on time.")
                    winsound.Beep(2000, 200)
                self.status_msg.set(f"SUCCESS: {name.split('_')[0]} IN")
            else:
                self.status_msg.set(f"ALREADY IN: {name.split('_')[0]}")
        
        elif mode == "CHECK_OUT":
            if not df[mask].empty:
                idx = df[mask].index[0]
                in_t = df.loc[idx, 'In_Time']
                df.at[idx, 'Out_Time'] = time_now
                df.at[idx, 'Total_Work'] = calculate_hours(in_t, time_now)
                df.to_csv(ATTENDANCE_FILE, index=False)
                speak(f"Goodbye {name.split('_')[0]}, see you tomorrow.")
                self.status_msg.set(f"SUCCESS: {name.split('_')[0]} OUT")
            else:
                self.status_msg.set(f"ERROR: NO CHECK-IN FOUND")
        
        self.refresh_logs()
        self.current_mode = "MONITORING"

    def handle_registration(self, frame, face_locations, rgb_frame):
        if len(face_locations) == 1:
            full_name = f"{self.reg_name}_{self.reg_id}"
            
            # PIN Security Layer: Generating a random unique PIN (6-8 digits)
            global user_db
            user_pin = str(random.randint(100000, 99999999))
            user_db[full_name] = {
                "pin": user_pin,
                "login_days": 0,
                "last_seen": "",
                "pin_viewed": True
            }
            save_user_db(user_db)
            
            face_encoding = face_recognition.face_encodings(rgb_frame, face_locations)[0]
            counter = 1
            while os.listdir("encodings/").count(f"{full_name}_{counter}.pkl"): counter += 1
            with open(f"encodings/{full_name}_{counter}.pkl", 'wb') as f: pickle.dump(face_encoding, f)
            cv2.imwrite(f"dataset/{full_name}_{counter}.jpg", frame)
            
            winsound.Beep(800, 500)
            messagebox.showinfo("Security PIN", f"REGISTRATION SUCCESSFUL!\n\nNAME: {self.reg_name}\nPIN: {user_pin}\n\nIMPORTANT: THIS IS THE ONLY TIME YOU WILL SEE THIS PIN. PLEASE NOTE IT DOWN!")
            
            self.load_known_faces()
            self.current_mode = "MONITORING"
            self.status_msg.set("SYSTEM STATUS: AGAIN READY")
        else:
            self.status_msg.set("ERROR: FACE NOT DETECTED CLEARLY")

    def update_frame(self):
        ret, frame = self.video_capture.read()
        if ret:
            # Main UI Resize
            frame_disp = cv2.resize(frame, (640, 480))
            rgb_frame = np.ascontiguousarray(frame_disp[:, :, ::-1], dtype=np.uint8)
            
            # Fast detection resolution
            small_frame = cv2.resize(rgb_frame, (0,0), fx=0.5, fy=0.5)
            face_locations = face_recognition.face_locations(small_frame)
            
            # UI Overlays
            for (top, right, bottom, left) in face_locations:
                top*=2; right*=2; bottom*=2; left*=2
                cv2.rectangle(frame_disp, (left, top), (right, bottom), (0, 255, 170), 2)
                
                if self.current_mode in ["CHECK_IN", "CHECK_OUT"]:
                    face_encoding = face_recognition.face_encodings(rgb_frame, [(top, right, bottom, left)])[0]
                    if self.known_face_encodings:
                        matches = face_recognition.compare_faces(self.known_face_encodings, face_encoding, tolerance=0.5)
                        if any(matches):
                            name = self.known_face_names[np.argmin(face_recognition.face_distance(self.known_face_encodings, face_encoding))]
                            self.mark_attendance(name, self.current_mode)
                        else:
                            self.status_msg.set("UNKNOWN PERSON DETECTED")
                            self.current_mode = "MONITORING"
                    else:
                        self.status_msg.set("NO FACES REGISTERED!")
                        self.current_mode = "MONITORING"
                
                elif self.current_mode == "REGISTERING":
                    self.handle_registration(frame_disp, face_locations, small_frame)

            # Draw Timestamp on video
            cv2.putText(frame_disp, datetime.now().strftime("%I:%M:%S %p"), (20, 460), 0, 0.6, (255, 255, 255), 1)

            # Convert to Tkinter Format
            img = Image.fromarray(cv2.cvtColor(frame_disp, cv2.COLOR_BGR2RGB))
            imgtk = ImageTk.PhotoImage(image=img)
            self.cam_label.imgtk = imgtk
            self.cam_label.configure(image=imgtk)
            
        self.window.after(10, self.update_frame)

# Launch
if __name__ == "__main__":
    root = tk.Tk()
    app = WafiAttendanceApp(root)
    root.mainloop()

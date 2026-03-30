# Face Recognition Attendance System

A Python-based face recognition system designed for office attendance management. It uses your webcam to detect and recognize employees, then logs their attendance automatically.

## 🎯 Project Features
- **Face Registration**: Capture and store employee face encodings from a webcam.
- **Real-time Recognition**: Detects multiple faces in the camera frame.
- **Attendance Logging**: Automatically saves Name, Date, and Time to a CSV file.
- **Duplicate Prevention**: Only marks attendance once per person, per day.
- **Audio Feedback**: Built-in sound notification on successful registration.

## 📂 Project Structure
```text
/dataset           # Stores employee photos (.jpg)
/encodings         # Stores face encodings (.pkl)
/attendance        # Contains attendance logs (attendance.csv)
register.py        # Run this first to register new employees
main.py            # Run this for the live attendance system
requirements.txt   # Required Python libraries
```

## ⚙️ Installation

### 1. Install Prerequisites (Windows)
Face recognition depends on `dlib`, which usually requires CMake and C++ Build Tools.
- Install [CMake](https://cmake.org/download/)
- Install [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) and select "Desktop development with C++".

### 2. Install Python Libraries
Run the following command in your terminal:
```bash
pip install -r requirements.txt
```

## 🚀 How to Use

### Step 1: Register Employees
Run `register.py` to add people to the system:
```bash
python register.py
```
1. Enter the Employee's **Name** and **ID**.
2. Face the webcam. When a green box appears around your face, press **'S'** to save.
3. Your photo and face data will be stored securely.

### Step 2: Run Attendance System
Once employees are registered, run `main.py`:
```bash
python main.py
```
- The system will start the webcam and scan faces.
- If it recognizes a registered face, it will log the attendance in `attendance/attendance.csv`.
- The entry is only recorded once per day per employee.
- Press **'Q'** to exit the system.

## 🛠️ Technical Stack
- **Python 3.x**
- **OpenCV**: Image processing and webcam handling.
- **Face Recognition**: Deep learning library for matching faces.
- **NumPy & Pandas**: Efficient data handling and CSV management.
- **SQLite (Optional)**: Can be upgraded to use a database for scale.
- **Winsound**: Native Windows sound notifications.

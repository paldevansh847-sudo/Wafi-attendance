import sys
import os

def check_requirements():
    try:
        import cv2
        import face_recognition
        import pickle
        import pandas
        import numpy
        import winsound
        return True
    except ImportError as e:
        print(f"\n--- MISSION LIBRARIES ---")
        print(f"Error: {e}")
        print("\nPossible solutions:")
        print("1. Run 'setup.bat' to install dependencies.")
        print("2. Or run: pip install opencv-python face_recognition pandas numpy")
        print("3. Ensure you have 'Visual Studio C++ Build Tools' installed.")
        input("\nPress ENTER to close...")
        sys.exit(1)

if __name__ == "__main__":
    # Check if libraries are installed before importing anything else
    check_requirements()
    
    # Now we can safely import and run the main logic
    import cv2
    import face_recognition
    import pickle
    import winsound
    import numpy as np

    def register_employee():
        try:
            os.makedirs("dataset", exist_ok=True)
            os.makedirs("encodings", exist_ok=True)

            name = input("Enter Name: ").strip()
            if not name: return
            emp_id = input("Enter ID: ").strip()
            if not emp_id: return
            # Clean name/ID to avoid invalid filenames
            name = "".join([c for c in name if c.isalnum() or c in (' ', '_')]).strip()
            emp_id = "".join([c for c in emp_id if c.isalnum() or c in (' ', '_')]).strip()
            full_name = f"{name}_{emp_id}"
            
            print("\n[CAMERA] Connecting...")
            video_capture = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            if not video_capture.isOpened():
                video_capture = cv2.VideoCapture(0) # Fallback
            
            if not video_capture.isOpened():
                print("ERROR: Camera failed. Ensure it is plugged in and other apps (Zoom/Teams) are closed.")
                input("Press ENTER..."); return

            print(f"\n--- Registration for: {full_name} ---")
            print("1. Click the camera window. 2. Look at the lens. 3. Press 'S' to Save.")

            while True:
                ret, frame = video_capture.read()
                if not ret: break

                # Fix for Python 3.13 / Numpy 2.x compatibility with Dlib
                rgb_frame = np.ascontiguousarray(frame[:, :, ::-1], dtype=np.uint8)
                face_locations = face_recognition.face_locations(rgb_frame)

                # Show real-time status in terminal
                if len(face_locations) > 0:
                    print(f"\r[STATUS] FACE DETECTED! (Found {len(face_locations)})   ", end="")
                else:
                    print(f"\r[STATUS] No face found... move closer!      ", end="")

                for (top, right, bottom, left) in face_locations:
                    cv2.rectangle(frame, (left, top), (right, bottom), (0, 255, 0), 2)
                    cv2.putText(frame, "READY: PRESS 'S'", (left, top-10), 0, 0.5, (0, 255, 0), 2)

                cv2.imshow('Registration - Press S to Save', frame)
                key = cv2.waitKey(1) & 0xFF
                
                # Check for both lowercase 's' and uppercase 'S'
                if key == ord('s') or key == ord('S'):
                    if len(face_locations) == 1:
                        try:
                            # Process and save (using the fixed array format)
                            face_encoding = face_recognition.face_encodings(rgb_frame, face_locations)[0]
                            counter = 1
                            while os.path.exists(f"encodings/{full_name}_{counter}.pkl"): counter += 1
                            
                            # Save ENCODING
                            with open(f"encodings/{full_name}_{counter}.pkl", 'wb') as f:
                                pickle.dump(face_encoding, f)
                            
                            # Save PHOTO
                            cv2.imwrite(f"dataset/{full_name}_{counter}.jpg", frame)
                            
                            # Show visual feedback
                            cv2.putText(frame, "SAVED!", (50, 50), 0, 1.2, (0, 255, 0), 3)
                            cv2.imshow('Registration - Press S to Save', frame)
                            cv2.waitKey(500) 
                            
                            winsound.Beep(1000, 400)
                            print(f"SUCCESS: Captured Variation {counter} for {name}!")
                        except Exception as file_err:
                            print(f"\n[SAVE ERROR] Could not save files: {file_err}")
                            print("Check if you have enough space or if folders are read-only.")

                    elif len(face_locations) == 0:
                        print("WARNING: No face detected. Move into better light or closer.")
                    else:
                        print("WARNING: Multiple faces detected. Keep only one person in frame.")
                elif key == ord('q'):
                    break

            video_capture.release()
            cv2.destroyAllWindows()
            print("Registration complete.")
            input("Press ENTER to close...")

        except Exception as e:
            print(f"General Error: {e}")
            input("Press ENTER...")

    register_employee()

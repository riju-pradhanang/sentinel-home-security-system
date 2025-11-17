import cv2
import cv2
import face_recognition
import pickle
import os
from datetime import datetime
import csv
from ultralytics import YOLO
import requests

# ======== INITIAL SETUP ========
# Load face encodings
with open("encodings.pkl", "rb") as f:
    known_encodings, known_names = pickle.load(f)

# Load YOLOv8 model for object detection
model = YOLO("yolov8s.pt")

# Directory setup
os.makedirs("strangers", exist_ok=True)
os.makedirs("alerts", exist_ok=True)
os.makedirs("logs", exist_ok=True)

STRANGER_LOG = "logs/stranger_log.csv"
PACKAGE_LOG = "logs/package_log.csv"

# Create log files with headers if missing
if not os.path.exists(STRANGER_LOG):
    with open(STRANGER_LOG, "w", newline="") as f:
        csv.writer(f).writerow(["Timestamp", "Image_File"])

if not os.path.exists(PACKAGE_LOG):
    with open(PACKAGE_LOG, "w", newline="") as f:
        csv.writer(f).writerow(["Timestamp", "Event", "Image_File"])

# Backend endpoint (Node/Express) to receive events
BACKEND_URL = os.environ.get('BACKEND_URL', 'http://localhost:3001/api/events')
DETECTION_URL = os.environ.get('DETECTION_URL', 'http://localhost:3001/api/live_detections')

# When running main.py we can optionally trigger the frontend camera to open so the
# user can interact from the browser. Set USE_FRONTEND_CAMERA=1 to trigger and exit.
# Default: '0' to keep running and send detections to frontend
USE_FRONTEND_CAMERA = os.environ.get('USE_FRONTEND_CAMERA', '0')
TRIGGER_URL = os.environ.get('TRIGGER_URL', 'http://localhost:3001/api/trigger_camera')

# ======== VIDEO STREAM ========
video = cv2.VideoCapture(0)

PACKAGE_PRESENT = False

print("🏠 Smart Home Security System Running...")
print("📡 Using YOLOv8 for object detection and face recognition")
print("🌐 Detection data will be sent to frontend in real-time")
print("Press 'q' to exit.")

# If requested, tell the Node backend to open the frontend camera UI
# Set USE_FRONTEND_CAMERA=1 to trigger frontend and exit
# Set USE_FRONTEND_CAMERA=0 to keep running and send detections to frontend
if USE_FRONTEND_CAMERA == '1':
    try:
        resp = requests.post(TRIGGER_URL, timeout=3)
        print(f"✅ Triggered frontend camera, backend responded: {resp.status_code}")
        print("📱 Open the frontend in your browser to access the camera UI.")
    except Exception as e:
        print(f"⚠️ Could not trigger frontend camera: {e}")
    # Exit since frontend will provide the camera stream/interactions
    raise SystemExit(0)
else:
    print("🔄 Running in background mode - detections will be sent to frontend")
    print("💡 Open frontend camera manually to see live detection overlays")

def post_event(event_type, image_path):
    try:
        # Read image file and send with proper filename
        with open(image_path, 'rb') as img_file:
            # Get filename from path
            filename = os.path.basename(image_path)
            # Ensure proper MIME type
            files = {'image': (filename, img_file, 'image/jpeg')}
            data = {'type': event_type}
            resp = requests.post(BACKEND_URL, files=files, data=data, timeout=10)
            if resp.status_code == 200:
                result = resp.json()
                print(f"✅ Event posted to backend: {event_type}")
                if result.get('event') and result['event'].get('imagePath'):
                    print(f"   Image saved at: {result['event']['imagePath']}")
            else:
                print(f"⚠️ Backend responded with status {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"❌ Could not post event to backend: {e}")

while True:
    ret, frame = video.read()
    if not ret:
        break

    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    # ======== FACE DETECTION & RECOGNITION ========
    face_locations = face_recognition.face_locations(rgb_frame)
    face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)
    
    # Collect detection data for frontend
    detected_faces = []
    stranger_detected = False

    for face_encoding, face_location in zip(face_encodings, face_locations):
        matches = face_recognition.compare_faces(known_encodings, face_encoding)
        name = "Stranger"

        if True in matches:
            name = known_names[matches.index(True)]

        top, right, bottom, left = face_location
        color = (0, 255, 0) if name != "Stranger" else (0, 0, 255)
        cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
        cv2.putText(frame, name, (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
        
        # Store detection data
        detected_faces.append({
            'name': name,
            'location': [int(left), int(top), int(right), int(bottom)],
            'is_stranger': name == "Stranger"
        })

        # Save stranger info
        if name == "Stranger":
            stranger_detected = True
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            filename = f"stranger_{timestamp}.jpg"
            filepath = os.path.join("strangers", filename)
            cv2.imwrite(filepath, frame)
            print(f"🚨 Stranger detected! Saved: {filename}")

            with open(STRANGER_LOG, "a", newline="") as f:
                csv.writer(f).writerow([timestamp, filename])

            # Post event to backend (non-blocking-ish)
            post_event('stranger', filepath)

    # ======== PACKAGE MONITORING WITH YOLOv8 ========
    results = model(frame)
    detections = results[0].boxes.data.tolist()

    person_detected = False
    package_detected = False
    detected_packages = []
    package_stolen_flag = False

    # Process all YOLOv8 detections
    for det in detections:
        x1, y1, x2, y2, conf, cls = det
        label = model.names[int(cls)]
        confidence = float(conf)

        # Track person detection
        if label == "person":
            person_detected = True

        # Track package-related items (YOLOv8 classes)
        if label in ["suitcase", "handbag", "backpack", "umbrella"]:
            package_detected = True
            detected_packages.append({
                'label': label,
                'location': [int(x1), int(y1), int(x2), int(y2)],
                'confidence': confidence
            })
        # Also detect boxes and other package-like objects
        elif label in ["box", "bottle", "cup", "bowl"]:
            package_detected = True
            detected_packages.append({
                'label': label,
                'location': [int(x1), int(y1), int(x2), int(y2)],
                'confidence': confidence
            })

    # Detect delivery
    if package_detected and not PACKAGE_PRESENT:
        PACKAGE_PRESENT = True
        print("📦 Package detected and being monitored.")

    # Detect possible theft
    elif not package_detected and PACKAGE_PRESENT:
        PACKAGE_PRESENT = False
        package_stolen_flag = True
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"package_stolen_{timestamp}.jpg"
        filepath = os.path.join("alerts", filename)
        cv2.imwrite(filepath, frame)
        print(f"🚨 PACKAGE STOLEN! Saved: {filename}")

        with open(PACKAGE_LOG, "a", newline="") as f:
            csv.writer(f).writerow([timestamp, "Package Stolen", filename])

        # Post event to backend
        post_event('package_stolen', filepath)

    # Send live detection data to frontend (including YOLOv8 detections)
    try:
        detection_data = {
            'faces': detected_faces,
            'packages': detected_packages,
            'stranger_detected': stranger_detected,
            'package_stolen': package_stolen_flag,
            'person_detected': person_detected,
            'package_detected': package_detected
        }
        requests.post(DETECTION_URL, json=detection_data, timeout=0.1)
    except Exception as e:
        # Non-blocking, don't slow down main loop
        pass

    # Display video with YOLOv8 detections and face recognition
    # Draw YOLOv8 detections on frame
    annotated_frame = results[0].plot()
    
    # Overlay face detection boxes on top
    for face in detected_faces:
        left, top, right, bottom = face['location']
        color = (0, 255, 0) if not face['is_stranger'] else (0, 0, 255)
        cv2.rectangle(annotated_frame, (left, top), (right, bottom), color, 2)
        cv2.putText(annotated_frame, face['name'], (left, top - 10), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
    
    cv2.imshow("🏠 Home Security Feed (YOLOv8 + Face Recognition)", annotated_frame)

    # Exit on keypress
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

video.release()
cv2.destroyAllWindows()

"""
Flask API service for processing images from frontend
Handles face recognition and package detection
"""
from flask import Flask, request, jsonify
from flask_cors import CORS
import cv2
import face_recognition
import pickle
import os
import numpy as np
from datetime import datetime
from ultralytics import YOLO
import base64
import tempfile

app = Flask(__name__)
CORS(app)

# Load face encodings
try:
    with open("encodings.pkl", "rb") as f:
        known_encodings, known_names = pickle.load(f)
    print(f"✅ Loaded {len(known_names)} known faces")
except Exception as e:
    print(f"⚠️ Could not load encodings.pkl: {e}")
    known_encodings = []
    known_names = []

# Load YOLOv8 model
try:
    model = YOLO("yolov8s.pt")
    print("✅ Loaded YOLOv8 model")
except Exception as e:
    print(f"⚠️ Could not load YOLOv8 model: {e}")
    model = None

# Package monitoring state
package_present = False

@app.route('/process_image', methods=['POST'])
def process_image():
    """Process image for face detection and package monitoring"""
    try:
        # Get image from request
        if 'image' not in request.files:
            return jsonify({'error': 'No image provided'}), 400
        
        file = request.files['image']
        if file.filename == '':
            return jsonify({'error': 'Empty file'}), 400

        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as tmp:
            file.save(tmp.name)
            tmp_path = tmp.name

        # Read image
        frame = cv2.imread(tmp_path)
        if frame is None:
            os.unlink(tmp_path)
            return jsonify({'error': 'Invalid image'}), 400

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = {
            'faces': [],
            'packages': [],
            'stranger_detected': False,
            'package_stolen': False
        }

        # ======== FACE DETECTION & RECOGNITION ========
        face_locations = face_recognition.face_locations(rgb_frame)
        face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)

        for face_encoding, face_location in zip(face_encodings, face_locations):
            name = "Stranger"
            if len(known_encodings) > 0:
                matches = face_recognition.compare_faces(known_encodings, face_encoding)
                if True in matches:
                    name = known_names[matches.index(True)]

            top, right, bottom, left = face_location
            results['faces'].append({
                'name': name,
                'location': [int(left), int(top), int(right), int(bottom)],
                'is_stranger': name == "Stranger"
            })

            if name == "Stranger":
                results['stranger_detected'] = True

        # ======== PACKAGE MONITORING ========
        global package_present
        if model is not None:
            detections = model(frame)
            boxes = detections[0].boxes.data.tolist()
            
            person_detected = False
            package_detected = False
            package_boxes = []

            for box in boxes:
                x1, y1, x2, y2, conf, cls = box
                label = model.names[int(cls)]

                if label in ["person"]:
                    person_detected = True
                
                # Detect packages and related items
                if label in ["suitcase", "handbag", "backpack", "umbrella"]:
                    package_detected = True
                    package_boxes.append({
                        'label': label,
                        'location': [int(x1), int(y1), int(x2), int(y2)],
                        'confidence': float(conf)
                    })
                # Also detect boxes and containers
                elif label in ["box", "bottle", "cup", "bowl"]:
                    package_detected = True
                    package_boxes.append({
                        'label': label,
                        'location': [int(x1), int(y1), int(x2), int(y2)],
                        'confidence': float(conf)
                    })

            results['packages'] = package_boxes

            # Detect delivery
            if package_detected and not package_present:
                package_present = True

            # Detect possible theft
            elif not package_detected and package_present:
                package_present = False
                results['package_stolen'] = True

        # Clean up temp file
        os.unlink(tmp_path)

        return jsonify(results)

    except Exception as e:
        print(f"Error processing image: {e}")
        if 'tmp_path' in locals() and os.path.exists(tmp_path):
            os.unlink(tmp_path)
        return jsonify({'error': str(e)}), 500

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'known_faces': len(known_names),
        'model_loaded': model is not None
    })

if __name__ == '__main__':
    print("🚀 Starting Flask API service on port 5001...")
    print("📡 API endpoints:")
    print("   POST /process_image - Process image for detection")
    print("   GET  /health - Health check")
    app.run(host='127.0.0.1', port=5001, debug=False)


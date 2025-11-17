import requests

# Update the URL to point to our Node.js backend
BACKEND_URL = 'http://localhost:3001/api/events'

def post_event(event_type, image_path):
    try:
        with open(image_path, 'rb') as img:
            files = {'image': ('image.jpg', img, 'image/jpeg')}
            data = {'type': event_type}
            response = requests.post(BACKEND_URL, files=files, data=data)
            if response.status_code == 200:
                print(f"✅ Successfully posted {event_type} event")
            else:
                print(f"❌ Failed to post event: {response.status_code}")
    except Exception as e:
        print(f"❌ Error posting event: {str(e)}")
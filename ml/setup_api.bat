@echo off
echo Installing Python dependencies for API service...
call venv\Scripts\activate
pip install flask flask-cors requests opencv-python face-recognition ultralytics numpy torch
echo.
echo Installation complete!
echo.
echo To run the API service:
echo   python api_service.py
pause


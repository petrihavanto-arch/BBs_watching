# This is a sample Python script.

# Press Shift+F10 to execute it or replace it with your code.
# Press Double Shift to search everywhere for classes, files, tool windows, actions, and settings.
import cv2

# Replace with your credentials and IP
USER = "skiffadiskaffadi"
PASS = "skaffadiskiffadi"
IP = "192.168.100.159"

# stream1 = High Quality (2K/4K), stream2 = Low Quality
rtsp_url = f"rtsp://{USER}:{PASS}@{IP}:554/stream1"

cap = cv2.VideoCapture(rtsp_url)

while True:
    ret, frame = cap.read()
    if not ret:
        print("Failed to grab frame")
        break

    cv2.imshow('Tapo C530WS Live Feed', frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()

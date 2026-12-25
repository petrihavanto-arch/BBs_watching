#! /usr/bin/env python3
import os
import cv2
import logging
import numpy as np
from dotenv import load_dotenv
import logging
from ultralytics import YOLO
from pathlib import Path

load_dotenv()

RAM_DISK = os.getenv("RAM_DISK")
debug_level = os.getenv("DEBUG_LEVEL")

YOLOMODEL = os.getenv("YOLOMODEL")

model=YOLO(YOLOMODEL)

logger = logging.getLogger(__name__)
#logging.basicConfig(filename='movdet.log', encoding='utf-8', level=logging.DEBUG)
logging.basicConfig(encoding='utf-8', level=debug_level,format='%(asctime)s %(funcName)s %(lineno)d %(message)s')

def tutki(kuva):
    logging.debug(f'Tutkitaan: {kuva}')




    # 2. Run YOLO inference
    results = model(frame, verbose=False)
    findings=[]

    # 3. Process detections
    for result in results:
        for box in result.boxes:
            label = model.names[int(box.cls[0])]
            conf = float(box.conf[0])
            coords = box.xywh[0]

            center_x = float(coords[0])
            center_y = float(coords[1])
            logger.info(f"Detected {label} ({conf:.2f})")
            findings.append([label, conf, center_x, center_y])

    w_boxes= result.plot()
    val={'items': findings, 'pic': w_boxes}
    return val



def cleanup_ramdisk(self, directory_path: str, keep_count: object = 10) -> None:
    # 1. Path object for the directory
    logging.debug(f'Siivotaan: {directory_path}')
    path = Path(directory_path)

    # 2. Get all .jpg and .jpeg files
    # Using rglob if you want subdirectories, or glob for just the folder
    files = list(path.glob('*.jp*g'))

    # 3. Sort files by modification time (newest first)
    # os.path.getmtime returns a timestamp; we sort descending
    files.sort(key=os.path.getmtime, reverse=True)

    # 4. Identify files to delete (everything after index 9)
    to_delete = files[keep_count:]

    # 5. Remove the files
    for file in to_delete:
        try:
            file.unlink()
            print(f"Deleted: {file.name}")
        except Exception as e:
            print(f"Error deleting {file.name}: {e}")

if __name__ == "__main__":
    frame = cv2.imread("/home/petri/.cache/uv/archive-v0/L7Ql4orxBzhrmWmL/ultralytics/assets/zidane.jpg")
    retval = tutki(kuva=frame)
    print(retval['items'])
    cv2.imwrite(retval.w_boxes)
    cv2.imshow("YOLO Detections",retval['pic'])
    cv2.waitKey()

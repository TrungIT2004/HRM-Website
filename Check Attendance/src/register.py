import cv2
import json
import numpy as np
import os
import sys
import psycopg2
from pathlib import Path
from deepface import DeepFace

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

# Import shared utilities
from face_utils import (
    BASE_DIR, CASCADES_DIR, FACE_DIR,
    YUNET_MODEL_PATH,
    DEEPFACE_MODEL, DETECTOR_BACKEND,
    DB_CONFIG,
    get_db_connection,
    get_yunet_detector,
    detect_faces_yunet,
    expand_and_crop_face,
    extract_face_embedding,
)

conn = get_db_connection()
cur = conn.cursor()

FACE_DIR.mkdir(parents=True, exist_ok=True)

if not YUNET_MODEL_PATH.exists():
    raise FileNotFoundError(f"YuNet model not found at {YUNET_MODEL_PATH}")

def user_exists(user_id):
    cur.execute("SELECT user_id FROM users WHERE user_id = %s", (user_id,))
    return cur.fetchone() is not None

def get_user_by_email(email):
    cur.execute(
        "SELECT user_id, first_name, last_name FROM users WHERE email = %s", (email,))
    return cur.fetchone()

def save_embedding_to_db(user_id, embedding_list):
    cur.execute(
        "UPDATE users SET face_embedding = %s WHERE user_id = %s",
        (json.dumps(embedding_list, ensure_ascii=False), user_id)
    )
    conn.commit()

def main():
    print("📸 Đăng ký khuôn mặt - Nhấn 's' để chụp, 'q' để thoát")
    print(f"[INFO] Model nhận diện: {DEEPFACE_MODEL} (512-dim) | Detector: YuNet")

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("❌ Không thể mở webcam!")
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    cv2.namedWindow("Dang ky", cv2.WINDOW_NORMAL)

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        cv2.putText(frame, "Nhan 's' de chup, 'q' hoac nut X de thoat", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.imshow("Dang ky", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        elif key == ord('s'):
            identifier = input("Nhập email hoặc user_id: ").strip()
            if not identifier:
                print("❌ Không được để trống!")
                continue

            user_id = None
            fullname = None
            if '@' in identifier:
                row = get_user_by_email(identifier)
                if row:
                    user_id = row[0]
                    fullname = f"{row[1]} {row[2]}"
                else:
                    print(f"❌ Không tìm thấy email {identifier}")
                    continue
            else:
                if user_exists(identifier):
                    user_id = identifier
                    cur.execute(
                        "SELECT first_name, last_name FROM users WHERE user_id = %s", (user_id,))
                    row = cur.fetchone()
                    if row:
                        fullname = f"{row[0]} {row[1]}"
                else:
                    print(f"❌ Không tìm thấy user_id {identifier}")
                    continue

            face_path = os.path.join(FACE_DIR, f"{user_id}.jpg")
            cv2.imwrite(face_path, frame)
            print(f"✅ Đã lưu ảnh tại {face_path}")

            face_locations = detect_faces_yunet(frame)
            if not face_locations:
                print("❌ Không tìm thấy khuôn mặt trong khung hình!")
                continue

            top, right, bottom, left = face_locations[0]
            x, y, w, h = left, top, right - left, bottom - top
            face_crop = expand_and_crop_face(frame, x, y, w, h)
            if face_crop.size == 0:
                print("❌ Không cắt được vùng khuôn mặt!")
                continue

            embedding = extract_face_embedding(face_crop)
            if embedding is None:
                print("❌ Không trích xuất được embedding từ khuôn mặt!")
                continue

            embedding_list = embedding.tolist()
            save_embedding_to_db(user_id, embedding_list)
            print(f"✅ Đã lưu embedding ({len(embedding_list)} chiều) cho user "
                  f"{user_id} ({fullname}) vào database")

        if cv2.getWindowProperty("Dang ky", cv2.WND_PROP_VISIBLE) < 1:
            break

    cap.release()
    cv2.destroyAllWindows()
    cur.close()
    conn.close()
    print("🔚 Đóng chương trình đăng ký.")

if __name__ == "__main__":
    main()
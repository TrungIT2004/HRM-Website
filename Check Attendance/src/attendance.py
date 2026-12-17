import cv2
import numpy as np
import datetime
import time
import os
import sys
import uuid
import requests
import argparse
from pathlib import Path

# Windows console (cp1252) can't encode Vietnamese print output
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Import shared utilities
from face_utils import (
    BASE_DIR, AUDIO_DIR, CASCADES_DIR, PHOTO_DIR,
    YUNET_MODEL_PATH, ANTI_SPOOF_MODEL_PATH,
    DEEPFACE_MODEL, DETECTOR_BACKEND,
    BBOX_EXPANSION_FACTOR,
    DB_CONFIG,
    RECOGNITION_THRESHOLD,
    ANTI_SPOOFING_ENABLED, ANTI_SPOOF_THRESHOLD, SPOOF_CONSECUTIVE_FRAMES,
    NUM_FRAMES_AGGREGATE, MIN_VALID_FRAMES,
    BACKEND_BASE_URL, ATTENDANCE_API_URL, OVERTIME_API_URL,
    get_db_connection,
    open_camera,
    get_yunet_detector,
    detect_faces_yunet,
    face_bbox,
    expand_and_crop_face,
    extract_face_embedding,
    aggregate_embeddings,
    load_employees,
    recognize_face_aggregated,
    preprocess_face_for_anti_spoof,
    check_anti_spoof,
)

# === AUDIO CONFIG ===
# Use pygame (supports MP3) as primary; winsound only plays WAV
import pygame
pygame.mixer.init()
SOUND_ENGINE = "pygame"

AUDIO_FILES = {
    "clock_in":             AUDIO_DIR / "clock_in.mp3",
    "clock_out":            AUDIO_DIR / "clock_out.mp3",
    "face_not_found":       AUDIO_DIR / "face_not_found.mp3",
    "face_not_registered":  AUDIO_DIR / "face_not_registered.mp3",
    "network_error":        AUDIO_DIR / "network_error.mp3",
    "system_error":         AUDIO_DIR / "system_error.mp3",
    "too_soon":             AUDIO_DIR / "too_soon.mp3",
    "not_working_day":      AUDIO_DIR / "not_working_day.mp3",
    "ot_clock_in":          AUDIO_DIR / "ot_clock_in.mp3",
    "ot_clock_out":         AUDIO_DIR / "ot_clock_out.mp3",
    "no_ot_record":         AUDIO_DIR / "no_ot_record.mp3",
    "insufficient_ot_time": AUDIO_DIR / "insufficient_ot_time.mp3",
    "invalid_time_in":      AUDIO_DIR / "invalid_time_in.mp3",
    "spoof_detected":       AUDIO_DIR / "spoof_detected.mp3",
}

# Consolidated status config: single source of truth
STATUS_CONFIG = {
    "in":                   {"sound": "clock_in",             "label": "VAO CA THUONG",       "color": (0, 255, 0),   "folder": "check_in",  "file": "clock_in"},
    "out":                  {"sound": "clock_out",            "label": "TAN CA THUONG",       "color": (0, 255, 255), "folder": "check_out", "file": "clock_out"},
    "ot_in":                {"sound": "ot_clock_in",          "label": "OT VAO CA",           "color": (0, 255, 0),   "folder": "ot_in",     "file": "ot_in"},
    "ot_out":               {"sound": "ot_clock_out",         "label": "OT TAN CA",           "color": (0, 255, 255), "folder": "ot_out",    "file": "ot_out"},
    "no_ot_record":         {"sound": "no_ot_record",         "label": "KHONG CO LICH OT DUOC DUYET", "color": (0, 0, 255), "folder": None,        "file": None},
    "insufficient_ot_time": {"sound": "insufficient_ot_time", "label": "CHUA DU GIO OT (Toi thieu 1h)", "color": (0, 0, 255), "folder": None,        "file": None},
    "invalid_ot_time":      {"sound": "invalid_time_in",      "label": "NGOAI KHUNG GIO TANG CA", "color": (0, 0, 255), "folder": None,        "file": None},
    "too_soon":             {"sound": "too_soon",             "label": "CHUA DU GIO (Can doi >1 tieng)", "color": (0, 0, 255), "folder": None,        "file": None},
    "not_working_day":      {"sound": "not_working_day",      "label": "KHONG CO LICH LAM VIEC / OT", "color": (0, 0, 255), "folder": None,        "file": None},
    "system_error":         {"sound": "system_error",         "label": "LOI DU LIEU HE THONG", "color": (0, 0, 255), "folder": None,        "file": None},
    "network_error":        {"sound": "network_error",        "label": "MAT KET NOI SERVER",    "color": (0, 0, 255), "folder": None,        "file": None},
}

# Cooldown configuration (seconds)
COOLDOWN_CONFIG = {
    "global": 4.0,
    "spoof": 5.0,
    "unrecognized": 3.0,
    "per_user": 3.0,
    "status_hold": 5.0,
    "process_interval": 1.0,
}

MODE_OT_TIMEOUT = 60.0

_last = {
    "global": 0.0,
    "spoof": 0.0,
    "unrecognized": 0.0,
    "per_user": {},
}

def _ready(key, now_ts):
    """Check if cooldown for key has elapsed."""
    if key == "per_user":
        return True  # handled per-user in caller
    return now_ts - _last[key] >= COOLDOWN_CONFIG[key]

def _mark(key, now_ts, user_id=None):
    """Mark cooldown for key as used."""
    if key == "per_user" and user_id:
        _last["per_user"][user_id] = now_ts
    else:
        _last[key] = now_ts

def _any_cooldown(now_ts):
    return (
        not _ready("global", now_ts) or
        not _ready("spoof", now_ts) or
        not _ready("unrecognized", now_ts) or
        any(now_ts - t < COOLDOWN_CONFIG["per_user"] for t in _last["per_user"].values())
    )

def runtime_clock():
    return cv2.getTickCount() / cv2.getTickFrequency()

def play_sound(sound_type):
    file_path = AUDIO_FILES.get(sound_type)
    if not file_path or not file_path.exists():
        print(f"⚠️ File âm thanh không tồn tại: {sound_type} ({file_path})")
        return False
    try:
        sound = pygame.mixer.Sound(str(file_path))
        sound.play()
        print(f"🔊 Đã phát âm thanh: {sound_type}")
        return True
    except Exception as e:
        print(f"⚠️ Lỗi phát âm thanh {sound_type}: {e}")
        return False

def get_employee_code(user_id) -> str:
    """Lay ma nhan vien (employee_code) tu database theo user_id."""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT employee_code FROM users WHERE user_id = %s", (user_id,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        if row and row[0]:
            return str(row[0])
    except Exception as e:
        print(f"[WARN] Khong lay duoc employee_code cho user {user_id}: {e}")
    return str(user_id)

# === API FUNCTIONS ===
def mark_regular_attendance(user_id, fullname, now):
    api_url = f"{ATTENDANCE_API_URL}/{user_id}"
    try:
        response = requests.put(api_url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            action = data.get("action")
            time_str = now.strftime('%H:%M:%S')
            if action == "CHECK_IN":
                print(f"[OK] {fullname} chấm công VÀO CA thường lúc {time_str}")
                return "in", None
            elif action == "CHECK_OUT":
                print(f"[OK] {fullname} chấm công TÂN CA thường lúc {time_str}")
                return "out", None
            else:
                return "system_error", None
        else:
            try:
                error_data = response.json()
                return None, error_data.get("errorCode")
            except Exception:
                return None, "SYSTEM_ERROR"
    except requests.exceptions.RequestException as e:
        print(f"[WARN] Lỗi kết nối API Ca thường: {e}")
        return "network_error", None

def mark_overtime_attendance(user_id, fullname, now):
    api_url = f"{OVERTIME_API_URL}/{user_id}"
    try:
        response = requests.put(api_url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            action = data.get("action")
            time_str = now.strftime('%H:%M:%S')
            if action == "CLOCK_IN":
                print(f"[OK] {fullname} chấm công OT VÀO CA lúc {time_str}")
                return "ot_in"
            elif action == "CLOCK_OUT":
                print(f"[OK] {fullname} chấm công OT TÂN CA lúc {time_str}")
                return "ot_out"
            else:
                return "system_error"
        else:
            try:
                error_data = response.json()
                error_code = error_data.get("errorCode")
                if error_code == "RECORD_NOT_FOUND":
                    print(f"[ERROR] {fullname}: Không có lịch OT nào được phê duyệt hôm nay.")
                    return "no_ot_record"
                elif error_code == "INSUFFICIENT_OT_TIME":
                    print(f"[ERROR] {fullname}: Chưa đủ thời gian OT (tối thiểu 1 tiếng).")
                    return "insufficient_ot_time"
                elif error_code == "INVALID_TIME":
                    print(f"[ERROR] {fullname}: {error_data.get('msg', 'Ngoài khung giờ chấm công tăng ca.')}")
                    return "invalid_ot_time"
                else:
                    print(f"[ERROR] {fullname}: Lỗi OT ({error_code}).")
                    return "system_error"
            except Exception:
                return "system_error"
    except requests.exceptions.RequestException as e:
        print(f"[WARN] Lỗi kết nối API OT: {e}")
        return "network_error"

def mark_attendance(user_id, fullname, now, mode="REGULAR"):
    if mode == "OVERTIME":
        return mark_overtime_attendance(user_id, fullname, now)

    status, error_code = mark_regular_attendance(user_id, fullname, now)
    if status is not None:
        return status

    if error_code == "NOT_WORK_DAY":
        return "not_working_day"
    elif error_code == "INSUFFICIENT_WORK_TIME":
        return "too_soon"
    else:
        return "system_error"

# === PHOTO STORAGE ===
def _strip_accents(text: str) -> str:
    """Chuyen tieng Viet co dau thanh khong dau (chi ky tu ASCII), de tranh loi ghi file tren Windows."""
    import unicodedata
    text = unicodedata.normalize("NFD", text or "")
    return "".join(c for c in text if unicodedata.category(c) != "Mn")

def save_scan_photo(user_id, fullname, status, now, frame):
    """
    Upload anh cham cong qua multipart POST den backend.
    Backend luu vao S3 (R2/RustFS) hoac local fallback.
    Object key tu backend: {prefix}/{yyyy}/{MM}/{dd}/{employeeCode}_{HHmmss}_{in|out}_{uuid8}.jpg
    Khong lam cham luong cham cong: moi loi duoc bat va chi in canh bao.
    Tra ve object_key (reference) da luu, hoac None neu that bai.
    """
    cfg = STATUS_CONFIG.get(status)
    if not cfg or not cfg["folder"]:
        return None

    try:
        employee_code = get_employee_code(user_id)
        safe_name = _strip_accents(fullname).replace(" ", "_") or "unknown"
        type_name = cfg["file"]  # "clock_in" / "clock_out" / "ot_in" / "ot_out"

        # Determine action for API: "in" or "out"
        action = "in" if type_name.endswith("_in") else "out"
        # OT photos go to the overtime endpoint; regular to attendance
        base_url = OVERTIME_API_URL if type_name.startswith("ot_") else ATTENDANCE_API_URL

        temp_dir = PHOTO_DIR / "temp"
        temp_dir.mkdir(parents=True, exist_ok=True)
        temp_path = temp_dir / f"{uuid.uuid4().hex[:8]}.jpg"

        ok = cv2.imwrite(str(temp_path), frame)
        if not ok:
            print(f"[WARN] Khong ghi duoc anh tam tai {temp_path}")
            return None

        # Upload via multipart POST to backend
        success, reference = upload_photo_to_backend(user_id, action, str(temp_path), base_url)

        # Keep local copy in attendance_photos/{folder}/
        local_dir = PHOTO_DIR / cfg["folder"]
        local_dir.mkdir(parents=True, exist_ok=True)
        local_path = local_dir / f"{employee_code}_{safe_name}_{now.strftime('%H_%M_%S')}_{type_name}.jpg"
        try:
            import shutil
            shutil.copy2(temp_path, local_path)
            print(f"[OK] Da luu anh local: {local_path}")
        except Exception as e:
            print(f"[WARN] Khong luu duoc anh local: {e}")

        try:
            temp_path.unlink()
        except Exception:
            pass

        if success:
            print(f"[OK] Da upload anh cham cong len backend: {reference}")
            return reference
        print(f"[WARN] Upload anh len backend that bai")
        return None
    except Exception as e:
        print(f"[WARN] Loi luu anh cham cong: {e}")
        return None

def upload_photo_to_backend(user_id: str, action: str, file_path: str,
                            base_url: str = ATTENDANCE_API_URL) -> tuple[bool, str | None]:
    """
    Upload anh cham cong qua multipart POST den backend.
    API: POST {base_url}/{user_id}/photo?action=in|out
    base_url = OVERTIME_API_URL cho OT, ATTENDANCE_API_URL cho ca thuong.
    Khong lam block luong cham cong: loi duoc bat va chi in canh bao.
    Tra ve (success, reference_key)
    """
    try:
        with open(file_path, "rb") as f:
            files = {"file": (os.path.basename(file_path), f, "image/jpeg")}
            resp = requests.post(
                f"{base_url}/{user_id}/photo",
                files=files,
                params={"action": action},
                timeout=15
            )
        if resp.status_code != 200:
            print(f"[WARN] Backend tra ve {resp.status_code} khi upload anh: {resp.text[:200]}")
            return False, None
        data = resp.json()
        reference = data.get("url")
        if not reference:
            print(f"[WARN] Phan hoi khong co url: {resp.text[:200]}")
            return False, None
        print(f"[OK] Da upload anh len backend: {reference}")
        return True, reference
    except Exception as e:
        print(f"[WARN] Upload anh len backend that bai: {e}")
        return False, None

# === MAIN LOOP ===
def run_attendance(mode="REGULAR"):
    mode = mode.upper()
    print("[INFO] Khởi tạo ArcFace recognition model...")
    from face_utils import get_recognition_model
    get_recognition_model()
    print("[OK] ArcFace w600k_r50 sẵn sàng")

    get_yunet_detector()

    conn = get_db_connection()
    cur = conn.cursor()
    employee_ids, employee_names, employee_embeddings = load_employees(cur)

    if not employee_embeddings:
        print("[WARN] Không có user nào đăng ký khuôn mặt hợp lệ.")
        cur.close()
        conn.close()
        return

    print(f"[OK] Đã tải {len(employee_embeddings)} user đã đăng ký.")
    print(f"[INFO] Model nhận diện: {DEEPFACE_MODEL} (512-dim)")
    print(f"[INFO] Detector: YuNet")
    print(f"[INFO] Anti-spoof: FP32 ONNX ({'ENABLED' if ANTI_SPOOFING_ENABLED else 'DISABLED'})")
    print(f"[INFO] Anti-spoof threshold: {ANTI_SPOOF_THRESHOLD}")
    print(f"[INFO] Frames để tổng hợp: {NUM_FRAMES_AGGREGATE} (tối thiểu {MIN_VALID_FRAMES})")
    print(f"[INFO] Ngưỡng nhận diện (cosine distance): {RECOGNITION_THRESHOLD}")

    cap = open_camera()
    if cap is None:
        print("[ERROR] Không mở được webcam. Kiểm tra camera có đang bị app khác chiếm (Teams/Zoom/Camera) rồi chạy lại.")
        return

    print("[OK] Hệ thống chấm công đang chạy...")
    print("[INFO] Nhấn 'm' để chuyển chế độ THƯỜNG/OT, 'q' hoặc nút X để thoát.")

    cv2.namedWindow("Cham cong", cv2.WINDOW_NORMAL)

    next_process_time = 0.0
    start_time = runtime_clock()

    last_response_ui = {}
    spoof_consecutive = 0

    status_text = None
    status_color = (255, 255, 255)
    status_until = 0.0

    face_embeddings_buffer = []
    current_face_bbox = None
    frames_since_detection = 0
    ot_mode_until = runtime_clock() + MODE_OT_TIMEOUT if mode == "OVERTIME" else None

    def show_status(text, color):
        nonlocal status_text, status_color, status_until
        status_text = text
        status_color = color
        status_until = runtime_clock() + COOLDOWN_CONFIG["status_hold"]

    read_failures = 0
    while True:
        ret, frame = cap.read()
        if not ret or frame is None:
            # 1 frame rớt (MSMF/USB) không được làm chết kiosk; bỏ sau ~1s liên tiếp.
            read_failures += 1
            if read_failures > 30:
                print("[ERROR] Webcam ngừng trả frame, thoát.")
                break
            time.sleep(0.03)
            continue
        read_failures = 0

        now_ts = runtime_clock()
        if mode == "OVERTIME" and ot_mode_until is not None and now_ts >= ot_mode_until:
            mode = "REGULAR"
            ot_mode_until = None
            print("[INFO] Hết 60 giây chờ OT, tự chuyển về chế độ THƯỜNG.")
            show_status("HET 60s - VE CHE DO THUONG", (0, 255, 0))
        due = now_ts >= next_process_time

        if due:
            next_process_time = now_ts + COOLDOWN_CONFIG["process_interval"]

            if not _any_cooldown(now_ts):
                face_locations = detect_faces_yunet(frame)
            else:
                face_locations = []
        else:
            face_locations = []

        for face_row in face_locations:
            top, right, bottom, left = face_bbox(face_row)
            cv2.rectangle(frame, (left, top), (right, bottom), (0, 255, 0), 2)

        if due and not _any_cooldown(now_ts) and len(face_locations) > 0:
            face_row = face_locations[0]
            top, right, bottom, left = face_bbox(face_row)
            current_face_bbox = (top, right, bottom, left)
            frames_since_detection = 0

            x, y, w, h = left, top, right - left, bottom - top
            face_crop = expand_and_crop_face(frame, x, y, w, h)

            if ANTI_SPOOFING_ENABLED:
                if face_crop.size > 0:
                    spoof_result = check_anti_spoof(face_crop)
                    is_real = spoof_result.get("is_real", True)
                    antispoof_score = spoof_result.get("antispoof_score", 1.0)

                    if not is_real or antispoof_score < ANTI_SPOOF_THRESHOLD:
                        spoof_consecutive += 1
                        if spoof_consecutive >= SPOOF_CONSECUTIVE_FRAMES:
                            attack_type = "spoof" if not is_real else "low_confidence"
                            print(f"[WARN] Anti-spoofing REJECTED: is_real={is_real}, score={antispoof_score:.3f}")

                            if _ready("spoof", now_ts):
                                play_sound("spoof_detected")
                                _mark("spoof", now_ts)
                                _mark("global", now_ts)

                            show_status(f"GIA MAO: {attack_type} (score={antispoof_score:.2f})", (0, 0, 255))
                            face_embeddings_buffer.clear()
                            continue
                        else:
                            print(f"[WARN] Anti-spoof marginal: is_real={is_real}, score={antispoof_score:.3f} "
                                  f"({spoof_consecutive}/{SPOOF_CONSECUTIVE_FRAMES})")
                            face_embeddings_buffer.clear()
                            continue
                    else:
                        spoof_consecutive = 0

            embedding = extract_face_embedding(frame, face_row)

            if embedding is not None:
                face_embeddings_buffer.append(embedding)
                if len(face_embeddings_buffer) > NUM_FRAMES_AGGREGATE:
                    face_embeddings_buffer.pop(0)
                print(f"[INFO] Frame {len(face_embeddings_buffer)}/{NUM_FRAMES_AGGREGATE} captured")

            if len(face_embeddings_buffer) >= MIN_VALID_FRAMES:
                user_id, fullname, recognition_error = recognize_face_aggregated(
                    face_embeddings_buffer, employee_embeddings, employee_ids, employee_names,
                    threshold=RECOGNITION_THRESHOLD
                )

                if user_id is not None:
                    last_response = _last["per_user"].get(user_id, 0.0)
                    if now_ts - last_response >= COOLDOWN_CONFIG["per_user"]:
                        now = datetime.datetime.now()
                        status = mark_attendance(user_id, fullname, now, mode=mode)
                        if mode == "OVERTIME" and status in ("ot_in", "ot_out"):
                            mode = "REGULAR"
                            ot_mode_until = None

                        cfg = STATUS_CONFIG.get(status, {})
                        sound_key = cfg.get("sound")
                        label = cfg.get("label", "LOI")
                        color = cfg.get("color", (0, 0, 255))

                        if sound_key:
                            play_sound(sound_key)
                            _mark("global", now_ts)

                        show_status(f"{fullname} - {label}", color)
                        _mark("per_user", now_ts, user_id=user_id)
                        last_response_ui[user_id] = (label, color)
                        face_embeddings_buffer.clear()

                        if cfg.get("folder"):
                            save_scan_photo(user_id, fullname, status, now, frame)
                    else:
                        label, color = last_response_ui.get(user_id, ("DANG XU LY", (255, 255, 255)))
                        show_status(f"{fullname} - {label}", color)
                else:
                    sound_for_error = "face_not_found" if recognition_error == "face_not_found" else "face_not_registered"
                    if _ready("unrecognized", now_ts):
                        if play_sound(sound_for_error):
                            _mark("unrecognized", now_ts)
                            _mark("global", now_ts)

                        if recognition_error == "face_not_found":
                            show_status("Khong nhan dien ro khuon mat", (0, 0, 255))
                        else:
                            show_status("Khong nhan dien (chua dang ky)", (0, 0, 255))
                        face_embeddings_buffer.clear()
        elif due:
            frames_since_detection += 1
            if frames_since_detection > 3:
                face_embeddings_buffer.clear()

        if status_text and runtime_clock() < status_until:
            cv2.putText(frame, status_text, (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, status_color, 2)

        if face_embeddings_buffer:
            progress_text = f"Frames: {len(face_embeddings_buffer)}/{NUM_FRAMES_AGGREGATE}"
            cv2.putText(frame, progress_text, (20, 70),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 0), 2)

        model_str = f"Model: {DEEPFACE_MODEL} | Detector: YuNet | Anti-spoof: FP32 ONNX"
        cv2.putText(frame, model_str, (10, 440),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)

        if mode == "OVERTIME":
            if ot_mode_until is not None:
                remaining = max(0, int(ot_mode_until - runtime_clock() + 0.999))
                mode_text = f"MODE: TANG CA (OT) - {remaining}s"
            else:
                mode_text = "MODE: TANG CA (OT)"
            mode_color = (0, 165, 255)
        else:
            mode_text = "MODE: CHAM CONG THUONG (Nhan 'm' de doi)"
            mode_color = (0, 255, 0)
        cv2.putText(frame, mode_text, (10, 468),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, mode_color, 2)

        cv2.imshow("Cham cong", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        if key == ord('m'):
            if mode == "REGULAR":
                mode = "OVERTIME"
                ot_mode_until = runtime_clock() + MODE_OT_TIMEOUT
                print(f"[INFO] Đã chuyển sang chế độ TĂNG CA (OT) trong {int(MODE_OT_TIMEOUT)}s.")
                show_status("DA CHUYEN SANG CHE DO TANG CA (OT)", (0, 165, 255))
            else:
                mode = "REGULAR"
                ot_mode_until = None
                print("[INFO] Đã chuyển về chế độ CHẤM CÔNG THƯỜNG.")
                show_status("DA CHUYEN VE CHE DO THUONG", (0, 255, 0))

        if cv2.getWindowProperty("Cham cong", cv2.WND_PROP_VISIBLE) < 1:
            break

    cap.release()
    cv2.destroyAllWindows()
    cur.close()
    conn.close()
    print("[INFO] Đóng chương trình.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-time", help="Set time for testing (YYYY-MM-DD HH:MM:SS)")
    parser.add_argument("--mode", choices=["REGULAR", "OVERTIME"], default="REGULAR", help="Attendance mode (default: REGULAR)")
    args = parser.parse_args()

    if args.test_time:
        try:
            from unittest.mock import patch
            import datetime as dt
            test_dt = dt.datetime.strptime(args.test_time, "%Y-%m-%d %H:%M:%S")
            with patch("datetime.datetime") as mock_dt:
                mock_dt.now.return_value = test_dt
                mock_dt.side_effect = lambda *a, **kw: dt.datetime(*a, **kw)
                run_attendance(mode=args.mode)
        except ImportError:
            print("[WARN] unittest.mock not available. Run without --test-time.")
            sys.exit(1)
    else:
        run_attendance(mode=args.mode)

if __name__ == "__main__":
    main()
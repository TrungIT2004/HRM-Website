"""Shared face preprocessing, detection, and embedding utilities for Check Attendance."""
import os
import json
import time
import cv2
import numpy as np
from pathlib import Path

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    _env_path = Path(__file__).resolve().parent.parent / ".env"
    if _env_path.exists():
        load_dotenv(_env_path)
except ImportError:
    # Fallback: manual parsing (for environments without python-dotenv)
    _env_path = Path(__file__).resolve().parent.parent / ".env"
    if _env_path.exists():
        for _line in _env_path.read_text(encoding="utf-8").splitlines():
            _line = _line.strip()
            if not _line or _line.startswith("#") or "=" not in _line:
                continue
            _key, _, _value = _line.partition("=")
            os.environ.setdefault(_key.strip(), _value.strip().strip('"').strip("'"))

# === PATHS ===
BASE_DIR = Path(__file__).parent
CASCADES_DIR = BASE_DIR / "cascades"
AUDIO_DIR = BASE_DIR / "audios"
PHOTO_DIR = BASE_DIR / "attendance_photos"
FACE_DIR = BASE_DIR / "faces"

# === MODEL PATHS ===
YUNET_MODEL_PATH = CASCADES_DIR / "face_detection_yunet_2023mar.onnx"
ANTI_SPOOF_MODEL_PATH = CASCADES_DIR / "anti_spoof.onnx"  # FP32 model
ARCFACE_MODEL_PATH = CASCADES_DIR / "arcface_w600k_r50.onnx"  # insightface w600k_r50, 512-d

# ArcFace 112x112 reference 5 points (right eye, left eye, nose, right mouth, left mouth)
ARCFACE_REF_POINTS = np.array([
    [38.2946, 51.6963],
    [73.5318, 51.5014],
    [56.0252, 71.7366],
    [41.5493, 92.3655],
    [70.7299, 92.2041],
], dtype=np.float32)

# === RECOGNITION CONFIG ===
# kept for backward-compat imports / log text
DEEPFACE_MODEL = "ArcFace (w600k_r50)"
DEEPFACE_DETECTOR = "yunet"
DETECTOR_BACKEND = "yunet"

# Single source of truth for bbox expansion (used by anti-spoof crop)
BBOX_EXPANSION_FACTOR = 1.5

# Recognition threshold (cosine distance) used by recognize_face_aggregated.
# Measured on real registration photos: same person ~0.26, different people ~0.72-0.83.
RECOGNITION_THRESHOLD = 0.45

# === DB CONFIG ===
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME", "hrm"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", ""),
}

# === ANTI-SPOOFING CONFIG ===
ANTI_SPOOFING_ENABLED = os.getenv("ANTI_SPOOF_ENABLED", "true").lower() == "true"
ANTI_SPOOF_THRESHOLD = float(os.getenv("ANTI_SPOOF_THRESHOLD", "0.5"))
SPOOF_CONSECUTIVE_FRAMES = int(os.getenv("SPOOF_CONSECUTIVE_FRAMES", "3"))

# === AGGREGATION CONFIG ===
NUM_FRAMES_AGGREGATE = int(os.getenv("NUM_FRAMES_AGGREGATE", "5"))
MIN_VALID_FRAMES = int(os.getenv("MIN_VALID_FRAMES", "3"))

# === BACKEND API CONFIG ===
BACKEND_BASE_URL = os.getenv("BACKEND_BASE_URL", "http://localhost:8081")
ATTENDANCE_API_URL = f"{BACKEND_BASE_URL}/api/attendances"
OVERTIME_API_URL = f"{BACKEND_BASE_URL}/api/overtime"

# === PHOTO UPLOAD CONFIG ===
# Camera uploads photos via multipart POST to backend (not direct R2 presigned)
# Action param: "in" for clock-in, "out" for clock-out

# === CACHE ===
_yunet_detector = None
_arcface_session = None
_arcface_input_name = None
_anti_spoof_session = None
_anti_spoof_input_name = None


def get_db_connection():
    import psycopg2
    return psycopg2.connect(**DB_CONFIG)


def open_camera(index: int = 0):
    """Mở webcam 640x480, thử lần lượt các backend (MSMF trên Windows hay lỗi -1072875772)."""
    backends = [cv2.CAP_DSHOW, cv2.CAP_ANY] if os.name == "nt" else [cv2.CAP_ANY]
    for backend in backends:
        cap = cv2.VideoCapture(index, backend)
        if not cap.isOpened():
            cap.release()
            continue
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        # Backend có thể mở được nhưng không trả frame đầu -> thử đọc vài lần.
        for _ in range(10):
            ret, frame = cap.read()
            if ret and frame is not None:
                print(f"[OK] Webcam opened via backend {cap.getBackendName()}")
                return cap
            time.sleep(0.05)
        cap.release()
    return None


def get_yunet_detector():
    global _yunet_detector
    if _yunet_detector is None:
        print(f"[INFO] Loading YuNet face detector...")
        if not YUNET_MODEL_PATH.exists():
            raise FileNotFoundError(f"YuNet model not found at {YUNET_MODEL_PATH}")
        _yunet_detector = cv2.FaceDetectorYN_create(
            model=str(YUNET_MODEL_PATH),
            config="",
            input_size=(640, 480),
            score_threshold=0.6,
            nms_threshold=0.3,
            top_k=5000,
            backend_id=cv2.dnn.DNN_BACKEND_OPENCV,
            target_id=cv2.dnn.DNN_TARGET_CPU,
        )
        print("[OK] YuNet detector loaded")
    return _yunet_detector


def detect_faces_yunet(frame: np.ndarray):
    """Detect faces using YuNet.

    Returns a list of raw YuNet rows: [x, y, w, h, 5x landmark (x,y), score].
    Use face_bbox(row) for the clipped (top, right, bottom, left) box and
    row[4:14] for the 5 alignment landmarks.
    """
    yunet = get_yunet_detector()
    yunet.setInputSize((frame.shape[1], frame.shape[0]))
    _, faces = yunet.detect(frame)

    if faces is None or len(faces) == 0:
        return []

    return [face for face in faces if face[2] > 0 and face[3] > 0]


def face_bbox(face_row: np.ndarray):
    """Return (top, right, bottom, left) clipped to nothing (raw) from a YuNet row."""
    x, y, w, h = face_row[:4].astype(int)
    return (y, x + w, y + h, x)


def expand_and_crop_face(frame: np.ndarray, x: int, y: int, w: int, h: int) -> np.ndarray:
    """
    Expand YuNet bbox by BBOX_EXPANSION_FACTOR and crop with reflect padding.
    Matches prepare_data.py logic: expand around center, pad with BORDER_REFLECT_101 if needed.
    """
    center_x = x + w // 2
    center_y = y + h // 2
    side_len = int(max(w, h) * BBOX_EXPANSION_FACTOR)

    x1 = center_x - side_len // 2
    y1 = center_y - side_len // 2
    x2 = x1 + side_len
    y2 = y1 + side_len

    pad_top = max(0, -y1)
    pad_bottom = max(0, y2 - frame.shape[0])
    pad_left = max(0, -x1)
    pad_right = max(0, x2 - frame.shape[1])

    crop_y1 = max(0, y1)
    crop_y2 = min(frame.shape[0], y2)
    crop_x1 = max(0, x1)
    crop_x2 = min(frame.shape[1], x2)

    face_crop = frame[crop_y1:crop_y2, crop_x1:crop_x2]

    if pad_top or pad_bottom or pad_left or pad_right:
        face_crop = cv2.copyMakeBorder(
            face_crop,
            pad_top, pad_bottom, pad_left, pad_right,
            cv2.BORDER_REFLECT_101
        )

    return face_crop


def get_recognition_model():
    """Load the ArcFace w600k_r50 ONNX session (512-d) via onnxruntime."""
    global _arcface_session, _arcface_input_name
    if _arcface_session is None:
        import onnxruntime as ort
        if not ARCFACE_MODEL_PATH.exists():
            raise FileNotFoundError(
                f"ArcFace model not found at {ARCFACE_MODEL_PATH}. "
                "Download w600k_r50 recognition ONNX into src/cascades/."
            )
        print("[INFO] Loading ArcFace recognition model: w600k_r50 (512-d)")
        sess_options = ort.SessionOptions()
        sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        _arcface_session = ort.InferenceSession(
            str(ARCFACE_MODEL_PATH),
            sess_options=sess_options,
            providers=["CPUExecutionProvider"],
        )
        _arcface_input_name = _arcface_session.get_inputs()[0].name
        print("[OK] Loaded ArcFace w600k_r50")
    return _arcface_session


def extract_face_embedding(frame: np.ndarray, face_row: np.ndarray) -> np.ndarray:
    """
    Align the face (YuNet 5 landmarks) to the ArcFace 112x112 template and
    return an L2-normalized 512-d embedding. Returns None on failure.
    """
    try:
        sess = get_recognition_model()
        points = np.asarray(face_row[4:14], dtype=np.float32).reshape(5, 2)
        M, _ = cv2.estimateAffinePartial2D(points, ARCFACE_REF_POINTS, method=cv2.LMEDS)
        if M is None:
            M, _ = cv2.estimateAffinePartial2D(points, ARCFACE_REF_POINTS)
        if M is None:
            return None

        aligned = cv2.warpAffine(frame, M, (112, 112), borderValue=0.0)
        rgb = cv2.cvtColor(aligned, cv2.COLOR_BGR2RGB).astype(np.float32)
        rgb = (rgb - 127.5) / 127.5
        blob = np.transpose(rgb, (2, 0, 1))[None, ...].astype(np.float32)

        out = sess.run(None, {_arcface_input_name: blob})[0].reshape(-1).astype(np.float64)
        norm = np.linalg.norm(out)
        return out / norm if norm > 0 else out

    except Exception as e:
        print(f"[WARN] Lỗi trích xuất embedding: {e}")
        return None


def aggregate_embeddings(embeddings_list):
    """Aggregate multiple embeddings by averaging, then L2 normalize."""
    if not embeddings_list:
        return None
    stacked = np.stack(embeddings_list, axis=0)
    mean_emb = np.mean(stacked, axis=0)
    norm = np.linalg.norm(mean_emb)
    if norm > 0:
        mean_emb = mean_emb / norm
    return mean_emb


def load_employees(cur):
    """Load employees with face embeddings from database."""
    cur.execute("""
        SELECT user_id, first_name, last_name, face_embedding
        FROM users
        WHERE face_embedding IS NOT NULL
    """)
    rows = cur.fetchall()

    employee_ids = []
    employee_names = []
    employee_embeddings = []

    for user_id, first_name, last_name, embedding in rows:
        try:
            if isinstance(embedding, str):
                emb_list = json.loads(embedding)
            elif hasattr(embedding, 'tolist'):
                emb_list = embedding.tolist()
            else:
                emb_list = list(embedding)

            emb_array = np.array(emb_list, dtype=np.float64)
            norm = np.linalg.norm(emb_array)
            if norm > 0:
                emb_array = emb_array / norm

            employee_ids.append(user_id)
            employee_names.append(f"{first_name} {last_name}")
            employee_embeddings.append(emb_array)
        except Exception as e:
            print(f"[ERROR] Lỗi chuyển đổi embedding user {user_id}: {e}")
            continue
    return employee_ids, employee_names, employee_embeddings


def recognize_face_aggregated(face_embeddings_buffer, employee_embeddings, employee_ids, employee_names, threshold=RECOGNITION_THRESHOLD):
    """Recognize face using aggregated embedding. Returns (user_id, fullname, error)."""
    if not face_embeddings_buffer:
        return None, None, "face_not_found"

    agg_embedding = aggregate_embeddings(face_embeddings_buffer)
    if agg_embedding is None:
        return None, None, "face_not_found"

    best_idx = -1
    best_similarity = -1.0

    for idx, emp_emb in enumerate(employee_embeddings):
        similarity = np.dot(agg_embedding, emp_emb)
        if similarity > best_similarity:
            best_similarity = similarity
            best_idx = idx

    distance = 1.0 - best_similarity  # cosine distance

    print(f"[INFO] Best match: {employee_names[best_idx] if best_idx >= 0 else 'None'} "
          f"(similarity={best_similarity:.4f}, distance={distance:.4f}, threshold={threshold})")

    if best_idx >= 0 and distance <= threshold:
        return employee_ids[best_idx], employee_names[best_idx], None

    return None, None, "face_not_registered"


# === ANTI-SPOOFING (FP32 ONNX) ===
def _load_anti_spoof_model():
    global _anti_spoof_session, _anti_spoof_input_name
    if _anti_spoof_session is None:
        if not ANTI_SPOOF_MODEL_PATH.exists():
            raise FileNotFoundError(f"Anti-spoof model not found at {ANTI_SPOOF_MODEL_PATH}")
        import onnxruntime as ort
        sess_options = ort.SessionOptions()
        sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        _anti_spoof_session = ort.InferenceSession(
            str(ANTI_SPOOF_MODEL_PATH),
            sess_options=sess_options,
            providers=["CPUExecutionProvider"]
        )
        _anti_spoof_input_name = _anti_spoof_session.get_inputs()[0].name
        print(f"[OK] Anti-spoof FP32 model loaded: {_anti_spoof_input_name}")


def preprocess_face_for_anti_spoof(face_crop_bgr: np.ndarray) -> np.ndarray:
    """
    Preprocess face crop for FP32 anti-spoof model.
    Matches prepare_data.py training pipeline: direct square resize + reflect padding + normalize [0,1], CHW format.
    NO letterbox - direct square resize like training data preparation.
    """
    face_rgb = cv2.cvtColor(face_crop_bgr, cv2.COLOR_BGR2RGB)
    INPUT_SIZE = 128

    h, w = face_rgb.shape[:2]
    interpolation = cv2.INTER_LANCZOS4 if max(h, w) < INPUT_SIZE else cv2.INTER_AREA
    face_resized = cv2.resize(face_rgb, (INPUT_SIZE, INPUT_SIZE), interpolation=interpolation)

    face_norm = face_resized.transpose(2, 0, 1).astype(np.float32) / 255.0
    blob = np.expand_dims(face_norm, axis=0)
    return blob


def check_anti_spoof(face_crop_bgr: np.ndarray) -> dict:
    """
    Run anti-spoofing inference on a face crop using FP32 ONNX model.
    Matches test_celeba_spoof_benchmark.py process_logits exactly:
    same preprocessing (preprocess_face_for_anti_spoof) and same output
    interpretation (index 0 = real, index 1 = spoof).
    """
    _load_anti_spoof_model()

    blob = preprocess_face_for_anti_spoof(face_crop_bgr)
    output = _anti_spoof_session.run([], {_anti_spoof_input_name: blob})[0][0]

    max_logit = np.max(output)
    exp_logits = np.exp(output - max_logit)
    probs = exp_logits / np.sum(exp_logits)
    real_prob = float(probs[0])
    spoof_prob = float(probs[1])
    is_real = real_prob > 0.5
    antispoof_score = real_prob

    return {
        "is_real": is_real,
        "antispoof_score": antispoof_score,
        "real_prob": real_prob,
        "spoof_prob": spoof_prob,
    }
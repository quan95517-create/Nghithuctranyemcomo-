import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# Đọc file mô hình dạng binary để tránh lỗi đường dẫn có dấu tiếng Việt
with open('models/face_landmarker.task', 'rb') as f:
    model_data = f.read()

base_options = python.BaseOptions(model_asset_buffer=model_data)
options = vision.FaceLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    num_faces=1,
    min_face_detection_confidence=0.6,
    min_tracking_confidence=0.6,
    output_face_blendshapes=True,
    output_facial_transformation_matrixes=True
)
detector = vision.FaceLandmarker.create_from_options(options)

def get_head_pose(matrix):
    """Tính góc Pitch (gật/ngẩng), Yaw (quay trái/phải), Roll (nghiêng) từ ma trận 4x4"""
    rmat = matrix[:3, :3]
    sy = np.sqrt(rmat[0, 0] ** 2 + rmat[1, 0] ** 2)
    pitch = np.arctan2(rmat[2, 1], rmat[2, 2])
    yaw = np.arctan2(-rmat[2, 0], sy)
    roll = np.arctan2(rmat[1, 0], rmat[0, 0])
    return np.degrees(pitch), np.degrees(yaw), np.degrees(roll)

def get_gaze_ratio(landmarks, w, h):
    """Tính tỷ lệ liếc mắt dựa trên tâm mống mắt (468, 473) và hai khóe mắt"""
    l_outer = np.array([landmarks[33].x * w, landmarks[33].y * h])
    l_inner = np.array([landmarks[133].x * w, landmarks[133].y * h])
    l_iris = np.array([landmarks[468].x * w, landmarks[468].y * h])

    r_inner = np.array([landmarks[362].x * w, landmarks[362].y * h])
    r_outer = np.array([landmarks[263].x * w, landmarks[263].y * h])
    r_iris = np.array([landmarks[473].x * w, landmarks[473].y * h])

    l_ratio = np.linalg.norm(l_iris - l_outer) / (np.linalg.norm(l_inner - l_outer) + 1e-6)
    r_ratio = np.linalg.norm(r_iris - r_inner) / (np.linalg.norm(r_outer - r_inner) + 1e-6)
    return (l_ratio + r_ratio) / 2.0

cap = cv2.VideoCapture(0)
timestamp_ms = 0

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        print("Khong mo duoc webcam!")
        break

    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
    timestamp_ms += 33
    result = detector.detect_for_video(mp_image, timestamp_ms)

    if result.face_landmarks:
        landmarks = result.face_landmarks[0]

        # Vẽ 478 điểm mốc khuôn mặt và 2 tâm mống mắt (chấm xanh lá)
        for idx, lm in enumerate(landmarks):
            cx, cy = int(lm.x * w), int(lm.y * h)
            if idx in [468, 473]:
                cv2.circle(frame, (cx, cy), 4, (0, 255, 0), -1)
            else:
                cv2.circle(frame, (cx, cy), 1, (200, 200, 200), -1)

        # Lấy góc xoay đầu (Head Pose)
        pitch, yaw, roll = get_head_pose(result.facial_transformation_matrixes[0])

        # Lấy hướng liếc mắt (Gaze Estimation)
        gaze_val = get_gaze_ratio(landmarks, w, h)
        gaze_text = "LIEC TRAI" if gaze_val < 0.43 else ("LIEC PHAI" if gaze_val > 0.57 else "NHIN THANG")

        # Lấy trạng thái chớp mắt
        blendshapes = {b.category_name: b.score for b in result.face_blendshapes[0]}
        blink_score = (blendshapes.get('eyeBlinkLeft', 0) + blendshapes.get('eyeBlinkRight', 0)) / 2.0

        # Hiển thị thông số
        cv2.putText(frame, f"Head Yaw (Trai/Phai): {yaw:.1f}", (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.putText(frame, f"Head Pitch (Len/Xuong): {pitch:.1f}", (20, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.putText(frame, f"Gaze: {gaze_text} ({gaze_val:.2f})", (20, 95), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 200, 0), 2)
        cv2.putText(frame, f"Blink: {'NHAM MAT' if blink_score > 0.5 else 'Mo'}", (20, 125), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255) if blink_score > 0.5 else (0, 255, 0), 2)

    cv2.imshow("MediaPipe - Head Pose & Gaze", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):  # Nhấn phím 'q' để tắt cửa sổ
        break

cap.release()
cv2.destroyAllWindows()
detector.close()
import numpy as np
import pandas as pd
import streamlit as st
from pathlib import Path

import firebase_admin
from firebase_admin import credentials, firestore

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "best.pt"
AI_LABEL = "pneumonia"   # ai추론 클래스 이름

TOOLS = [
    ("🔍 확대/축소", "zoom"),
    ("✋ 화면 이동", "pan"),
    ("📏 길이 측정", "measure"),
    ("☀️ 밝기 조절", "brightness"),
    ("◑ 대비 조절", "contrast"),
    ("🔄 대칭/회전", "transform"),
    ("🪟 window 표시", "window"),
    ("✏️ 그리기", "draw"),
]
STATUS_LABELS = {"registered": "판독 대기", "in_review": "판독 중", "reviewed": "판독 완료"}
LESION_LABELS = {
    "pneumonia": "폐렴 (Pneumonia)",
    "nodule": "결절 (Nodule)",
    "mass": "종괴 (Mass)",
    "consolidation": "경화 (Consolidation)",
    "effusion": "흉수 (Effusion)",
    "pneumothorax": "기흉 (Pneumothorax)",
    "cardiomegaly": "심비대 (Cardiomegaly)",
    "measurement": "길이 측정",
    "other": "기타",
}
LABEL_COLORS = {
    "pneumonia": "#FF6B00", "nodule": "#FF3B30", "mass": "#FF9500", "consolidation": "#FFCC00", "effusion": "#34C759",
    "pneumothorax": "#AF52DE", "cardiomegaly": "#FF2D55", "measurement": "#00E5FF", "other": "#5AC8FA",
}
SHAPES = {"rect": "사각형", "ellipse": "타원", "arrow": "화살표", "line": "직선"}
WINDOW_PRESETS = ["DICOM 기본값", "자동", "직접 입력"]
VIEW_DEFAULTS = {
    "zoom": 1.0, "pan_x": 0.5, "pan_y": 0.5, "brightness": 0, "contrast": 1.0,
    "flip_h": False, "flip_v": False, "rotation": 0, "window_preset": "DICOM 기본값", "show_window_info": True,
}


# ==========================================
# 데이터 조회 함수 (구현 필요)
# ==========================================

def load_study(study_id: str | None) -> dict | None:
    """상세 화면에 띄울 검사 문서를 반환하는 함수입니다.

    [구현해야 할 내용]
    1. Firestore studies/{study_id} 문서 조회 (없으면 None 반환)
    2. 보기 권한 확인: 관리 담당자이거나, 내 uid가 registered_by 또는 reviewer 인 경우만
    3. registered_by, reviewer는 uid이므로 users 컬렉션에서 이름으로 바꿔서
       "registered_by_name", "reviewer_name"으로 같이 반환
    4. 반환 형태: studies 문서 필드 + study_id
    """
    # TODO: 위 내용을 구현한 뒤 아래 샘플 데이터를 지우세요.
    return {
        "study_id": study_id or "STD-101",
        "patient_id": "PT-0001",
        "patient_name": "HONG GILDONG",
        "patient_sex": "M",
        "patient_age": 46,
        "study_date": "2026-11-02",
        "modality": "DX",
        "view_position": "PA",
        "pixel_spacing": [0.35, 0.35],
        "dcm_path": "dicom/PT-0001_20261102.dcm",
        "registered_by_name": "이등록",
        "reviewer_name": "박판독",
        "status": "in_review",
        "report": "",
    }


def load_dicom_image(dcm_path: str) -> dict:
    """DICOM 파일을 읽어 영상 데이터를 반환하는 함수입니다.

    [구현해야 할 내용]
    1. pydicom.dcmread()로 파일 읽기 (예: data/dicom/xxx.dcm)
    2. ds.pixel_array를 float32로 변환하고 RescaleSlope/RescaleIntercept 적용
    3. DICOM의 WindowCenter(0028,1050), WindowWidth(0028,1051) 읽기
       (값이 여러 개면 첫 번째, 없으면 calc_auto_window()로 계산)
    4. PhotometricInterpretation이 MONOCHROME1이면 invert=True
    5. 반환 형태: {"pixels": 2차원 배열, "window_center": float, "window_width": float, "invert": bool}
       (@st.cache_resource를 붙이면 같은 파일을 다시 읽지 않아 빨라짐)
    """
    # TODO: 위 내용을 구현한 뒤 아래 샘플 데이터를 지우세요.
    return {"pixels": _make_sample_xray(), "window_center": 128.0, "window_width": 256.0, "invert": False}


def load_annotations(study_id: str) -> list[dict]:
    """저장된 주석 목록을 반환하는 함수입니다.

    [구현해야 할 내용]
    1. Firestore studies/{study_id}/annotations 하위 컬렉션 전체 조회
    2. 각 문서를 {"annotation_id": 문서ID, "type", "points", "label", "length_mm", "memo", "color"}
       형태로 바꿔서 리스트로 반환
    """
    # TODO: 위 내용을 구현한 뒤 아래 샘플 데이터를 지우세요.
    return [
        {"annotation_id": "ANN-1", "type": "rect", "points": [{"x": 110, "y": 125}, {"x": 155, "y": 175}],
         "label": "nodule", "length_mm": None, "memo": "우상엽 결절 의심 (예시)", "color": "#FF3B30"},
        {"annotation_id": "ANN-2", "type": "line", "points": [{"x": 112, "y": 150}, {"x": 152, "y": 150}],
         "label": "measurement", "length_mm": 14.0, "memo": "결절 장경 (예시)", "color": "#00E5FF"},
    ]


# ==========================================
# 영상 처리 함수 (구현필요)
# 화면 처리 순서: Windowing → 밝기/대비 → 주석 그리기 → 대칭/회전 → 확대/이동
# ==========================================

def calc_auto_window(pixels: np.ndarray) -> tuple[float, float]:
    """픽셀값 분포로 Window Center/Width를 자동 계산하는 함수입니다.

    [구현해야 할 내용]
    1. np.percentile(pixels, [1, 99])로 아래쪽 1%, 위쪽 1% 값을 구함 (lo, hi)
    2. center = (lo + hi) / 2, width = hi - lo 반환
    """
    # TODO: 위 내용을 구현한 뒤 아래 샘플 값을 지우세요.
    return 128.0, 200.0


def apply_window(pixels: np.ndarray, center: float, width: float, invert: bool) -> np.ndarray:
    """Window Center/Width를 적용해 0~255 uint8 이미지로 바꾸는 함수입니다.

    [구현해야 할 내용]
    1. low = center - width / 2
    2. out = (pixels - low) / width 를 0~1로 자르기 (np.clip)
    3. invert가 True면 out = 1 - out (MONOCHROME1)
    4. (out * 255).astype(np.uint8) 반환
    """
    # TODO: 위 내용을 구현하세요. (지금은 받은 영상을 그대로 반환)
    return pixels


def apply_brightness_contrast(image: np.ndarray, brightness: int, contrast: float) -> np.ndarray:
    """밝기(-100~100)와 대비(0.2~3.0배)를 적용하는 함수입니다.

    [구현해야 할 내용]
    1. 중간 밝기 127.5를 기준으로 대비 적용: (image - 127.5) * contrast + 127.5
    2. 밝기 더하기: + brightness
    3. 0~255로 자른 뒤 uint8로 반환
    """
    # TODO: 위 내용을 구현하세요. (지금은 받은 영상을 그대로 반환)
    return image


def draw_annotations(image: np.ndarray, annotations: list[dict], pending_points: list) -> np.ndarray:
    """저장된 주석과 작성 중인 점을 영상 위에 그리는 함수입니다.

    [구현해야 할 내용]
    1. 흑백 영상을 컬러로 변환: cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    2. 주석 type별로 그리기 (points의 두 점 사용, color는 "#RRGGBB" → (B, G, R)로 변환)
       - rect   : cv2.rectangle
       - ellipse: cv2.ellipse (두 점을 감싸는 타원)
       - arrow  : cv2.arrowedLine
       - line   : cv2.line + 길이(length_mm) 글자 (cv2.putText)
    3. pending_points(작성 중인 점)는 노란 점으로 표시
    4. 화면 표시용으로 RGB로 변환해서 반환 (cv2.COLOR_BGR2RGB)
    ※ 주석 좌표는 '원본 영상 픽셀 좌표'이므로 대칭/회전/확대보다 먼저 그려야 위치가 맞음
    """
    # TODO: 위 내용을 구현하세요. (지금은 받은 영상을 그대로 반환)
    return image


def apply_transform(image: np.ndarray, flip_h: bool, flip_v: bool, rotation: int) -> np.ndarray:
    """좌우/상하 대칭과 90도 단위 회전을 적용하는 함수입니다.

    [구현해야 할 내용]
    1. flip_h면 cv2.flip(image, 1), flip_v면 cv2.flip(image, 0)
    2. rotation(0/90/180/270, 시계 방향)에 맞게 cv2.rotate 적용
       90 → cv2.ROTATE_90_CLOCKWISE, 180 → cv2.ROTATE_180, 270 → cv2.ROTATE_90_COUNTERCLOCKWISE
    """
    # TODO: 위 내용을 구현하세요. (지금은 받은 영상을 그대로 반환)
    return image


def apply_zoom_pan(image: np.ndarray, zoom: float, pan_x: float, pan_y: float) -> np.ndarray:
    """확대(zoom배)와 화면 이동(pan_x, pan_y: 0~1 비율)을 적용하는 함수입니다.

    [구현해야 할 내용]
    1. 잘라낼 크기: crop_w = w / zoom, crop_h = h / zoom
    2. 잘라낼 시작점: x0 = pan_x * w - crop_w / 2 (0 ~ w - crop_w 범위로 제한), y0도 같은 방식
    3. image[y0:y0+crop_h, x0:x0+crop_w] 반환
    """
    # TODO: 위 내용을 구현하세요. (지금은 받은 영상을 그대로 반환)
    return image


def measure_distance(p1: tuple, p2: tuple, pixel_spacing: list | None) -> float | None:
    """두 점 사이의 길이(mm)를 계산하는 함수입니다.

    [구현해야 할 내용]
    1. dx = x2 - x1, dy = y2 - y1 (원본 픽셀 좌표)
    2. pixel_spacing = [세로 간격, 가로 간격] (mm)
       길이 = sqrt((dx * 가로 간격)^2 + (dy * 세로 간격)^2)
    3. pixel_spacing이 없으면 None 반환 (화면에는 픽셀 길이로 표시)
    """
    # TODO: 위 내용을 구현한 뒤 아래 샘플 값을 지우세요.
    return 12.3


# ==========================================
# 동작 함수 (팀원 구현 영역)
# ==========================================
@st.cache_resource(show_spinner=False)
def get_db():
    """Firestore 클라이언트 (앱 전체에서 한 번만 초기화)"""
    if not firebase_admin._apps:
        # secrets.toml에 경로가 있으면 사용, 없으면 app.py 옆의 serviceAccountKey.json
        try:
            key_path = st.secrets["firebase"]["service_account_path"]
        except Exception:
            key_path = "serviceAccountKey.json"
        key_file = Path(__file__).resolve().parent.parent / key_path
        firebase_admin.initialize_app(credentials.Certificate(str(key_file)))
    return firestore.client()

def handle_select_tool(tool_name: str) -> None:
    """좌측 도구 버튼 클릭 시 호출되는 함수입니다.
    (어떤 도구가 선택됐는지는 화면 코드가 st.session_state["active_tool"]에 저장함)

    [구현해야 할 내용]
    1. 도구가 바뀌면 작성 중이던 점(st.session_state["pending_points"]) 초기화
    2. 필요하면 도구별 추가 초기화 (예: window 도구를 처음 누르면 기본 Window 값으로 맞추기)
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write(f"{tool_name} 버튼 클릭")

def save_annotation(study_id: str, annotation: dict) -> str:
    """주석 1개를 Firestore에 저장하고 새 주석 ID를 반환한다.

    1. studies/{study_id}/annotations 에 문서 추가
    2. 검사 status가 "registered"(판독 대기)면 "in_review"(판독 중)로 변경
    """
    study_ref = get_db().collection("studies").document(study_id)

    # Firestore에 저장할 수 있는 기본 자료형(float, str, None)으로 정리
    data = {
        "type": annotation["type"],
        "points": [{"x": float(p["x"]), "y": float(p["y"])} for p in annotation["points"]],
        "label": annotation["label"],
        "length_mm": float(annotation["length_mm"]) if annotation.get("length_mm") is not None else None,
        "memo": annotation.get("memo", ""),
        "color": annotation.get("color", "#FF3B30"),
    }
    _, ann_ref = study_ref.collection("annotations").add(data)

    study = study_ref.get().to_dict() or {}
    if study.get("status") == "registered":
        study_ref.update({"status": "in_review"})

    return ann_ref.id


def handle_save_annotation(study_id: str, annotation: dict) -> None:
    """'측정값 저장' 또는 '주석 저장' 버튼 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. annotation 확인
       {"type", "points": [{"x","y"}, {"x","y"}], "label", "length_mm", "memo", "color"}
    2. Firestore studies/{study_id}/annotations 에 문서 추가 (.add(annotation))
    3. 검사 status가 "registered"면 "in_review"로 변경
    4. st.session_state["pending_points"] = [] 로 초기화
    5. st.toast("주석을 저장했습니다.") 후 st.rerun()
    """

    # ai 기능 구현하면서 제가 같이 구현했습니다.
    # 구현할 필요 없어요(202212129)
    save_annotation(study_id, annotation)
    st.session_state["pending_points"] = []
    st.toast("주석을 저장했습니다.")
    st.rerun()
    st.write(f"주석 저장 버튼 클릭: study_id={study_id}, annotation={annotation}")


def handle_delete_annotation(study_id: str, annotation_id: str) -> None:
    """주석 목록의 '삭제' 버튼 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. Firestore studies/{study_id}/annotations/{annotation_id} 문서 삭제
    2. st.toast("주석을 삭제했습니다.") 후 st.rerun()
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write(f"주석 삭제 버튼 클릭: study_id={study_id}, annotation_id={annotation_id}")


def handle_save_report(study_id: str, report_text: str) -> None:
    """판독문 '저장' 버튼 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. 권한 확인: 배정된 검토 담당자(reviewer == 내 uid) 또는 관리 담당자만 저장 가능
    2. 내용이 비어 있으면 st.error 표시 후 종료
    3. Firestore studies/{study_id} 문서 update
       {"report": report_text, "status": "reviewed"}
    4. 성공 시 st.toast("판독문을 저장했습니다."), 실패 시 st.error
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write(f"판독문 저장 버튼 클릭: study_id={study_id}, 내용={report_text!r}")


def handle_back_to_list() -> None:
    """'← 리스트로' 버튼 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. st.session_state["page"] = "list" 로 변경
    2. st.rerun() 호출
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write("리스트로 버튼 클릭")


def _make_sample_xray(size: int = 400) -> np.ndarray:
    """(샘플 데이터용) 흉부 X-ray처럼 보이는 흑백 이미지. 구현이 끝나면 지워도 됩니다."""
    y, x = np.mgrid[0:size, 0:size] / size
    img = 0.75 - 0.15 * np.abs(x - 0.5)
    for cx in (0.32, 0.68):  # 폐
        img -= 0.45 * np.exp(-(((x - cx) / 0.14) ** 2 + ((y - 0.5) / 0.3) ** 2) * 2)
    img += 0.3 * np.exp(-(((x - 0.54) / 0.11) ** 2 + ((y - 0.63) / 0.11) ** 2) * 2)  # 심장
    img += 0.25 * np.exp(-(((x - 0.33) / 0.025) ** 2 + ((y - 0.38) / 0.025) ** 2))  # 결절
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)

# ==========================================
# AI 추론 (폐렴 탐지)
# ==========================================
@st.cache_resource(show_spinner="AI 모델을 불러오는 중...")
def load_ai_model():
    """cache_resource를 이용해 ai모델을 한 번만 불러와 재사용한다."""
    from ultralytics import YOLO  # ultralytics가 없어도 다른 기능은 동작하도록 함수 안에서 import

    return YOLO(str(MODEL_PATH))

def run_ai_inference(image_data: dict, conf: float = 0.25) -> list[dict]:
    """원본 영상에서 폐렴 의심 부위를 찾아 주석(dict) 목록으로 반환한다.

    - 사용자가 조절한 밝기/회전/확대가 아니라 DICOM 기본 Window를 적용한 '원본 방향' 영상을 넣는다.
      → YOLO 결과 좌표가 곧 원본 픽셀 좌표가 되어 그대로 저장할 수 있다.
    - conf: 이 값보다 신뢰도가 낮은 박스는 버린다.
    """
    # 1) DICOM → 0~255 영상 (학습할 때 이미지를 만든 방식과 같아야 결과가 좋음)
    image = apply_window(
        image_data["pixels"],
        image_data["window_center"],
        image_data["window_width"],
        image_data.get("invert", False),
    )
    image = _to_displayable(image)          # apply_window 구현 전에도 uint8이 되도록

    # 2) 흑백(H, W) → 3채널(H, W, 3). YOLO는 3채널 입력을 받는다.
    if image.ndim == 2:
        image = np.stack([image] * 3, axis=-1)

    # 3) 추론 (640으로 줄였다가 결과 좌표는 원래 크기로 자동 복원됨)
    result = load_ai_model().predict(image, imgsz=640, conf=conf, verbose=False)[0]

    # 4) 박스 → 주석 형식
    boxes = result.boxes.xyxy.cpu().numpy()     # [[x1, y1, x2, y2], ...]
    scores = result.boxes.conf.cpu().numpy()    # [0.87, ...]
    annotations = []
    for (x1, y1, x2, y2), score in zip(boxes, scores):
        annotations.append({
            "type": "rect",
            "points": [
                {"x": round(float(x1), 1), "y": round(float(y1), 1)},
                {"x": round(float(x2), 1), "y": round(float(y2), 1)},
            ],
            "label": AI_LABEL,
            "length_mm": None,
            "memo": f"AI 추론 (신뢰도 {score:.2f})",
            "color": LABEL_COLORS[AI_LABEL],
        })
    return annotations

def handle_ai_inference(study_id: str, image_data: dict, conf: float) -> None:
    """'AI 추론' 버튼 클릭 시 호출: 폐렴 위치를 찾아 사각형 주석으로 자동 추가"""
    if not MODEL_PATH.exists():
        st.error(f"모델 파일이 없습니다: {MODEL_PATH}")
        return
    try:
        with st.spinner("AI가 폐렴 의심 부위를 찾는 중..."):
            annotations = run_ai_inference(image_data, conf)
    except ImportError:
        st.error("ultralytics가 설치되어 있지 않습니다. `pip install ultralytics` 후 다시 실행하세요.")
        return
    except Exception as e:
        st.error(f"AI 추론 중 오류가 발생했습니다: {e}")
        return

    if not annotations:
        st.info("폐렴 의심 부위를 찾지 못했습니다. 신뢰도 기준을 낮춰 보세요.")
        return

    try:
        for ann in annotations:
            save_annotation(study_id, ann)
    except Exception as e:
        st.error(f"주석 저장 중 오류가 발생했습니다: {e}")
        return

    st.toast(f"AI 주석 {len(annotations)}개를 추가했습니다.")
    st.rerun()


# ==========================================
# UI 상태 관리 (화면 코드)
# 위젯 값은 위젯이 화면에서 사라지면 같이 지워지므로
# 실제 값은 st.session_state["viewer"]에 따로 보관한다.
# ==========================================

def _vs() -> dict:
    return st.session_state["viewer"]


def _init_viewer_state(study_id: str, image_data: dict) -> None:
    if st.session_state.get("viewer_study_id") == study_id:
        return
    st.session_state["viewer_study_id"] = study_id
    wc, ww = image_data["window_center"], image_data["window_width"]
    st.session_state["viewer"] = {**VIEW_DEFAULTS, "wc": wc, "ww": ww, "default_wc": wc, "default_ww": ww}
    st.session_state["active_tool"] = None
    st.session_state["pending_points"] = []
    for key in [k for k in st.session_state.keys() if str(k).startswith("vw_")]:
        del st.session_state[key]


def _widget(name: str) -> str:
    """viewer 값과 연결된 위젯 key를 만들고 현재 값을 채워 둔다."""
    key = f"vw_{name}"
    if key not in st.session_state:
        st.session_state[key] = _vs()[name]
    return key


def _reset_view(*names: str) -> None:
    names = names or tuple(VIEW_DEFAULTS.keys())
    for name in names:
        _vs()[name] = VIEW_DEFAULTS[name]
        st.session_state.pop(f"vw_{name}", None)
    if "window_preset" in names:
        _vs()["wc"], _vs()["ww"] = _vs()["default_wc"], _vs()["default_ww"]
        st.session_state.pop("vw_wc", None)
        st.session_state.pop("vw_ww", None)


def _to_displayable(image: np.ndarray) -> np.ndarray:
    """st.image로 보여줄 수 있게 0~255 uint8로 맞춘다. (영상 처리 함수가 구현되기 전 대비)"""
    if image.dtype == np.uint8:
        return image
    lo, hi = float(image.min()), float(image.max())
    return ((image - lo) / max(hi - lo, 1e-6) * 255).astype(np.uint8)


# ==========================================
# UI 외형 렌더링
# ==========================================

def _render_tool_options(tool: str | None, study: dict, pixels: np.ndarray) -> None:
    vs = _vs()
    if tool is None:
        st.caption("도구를 선택하면 여기에 옵션이 표시됩니다.")
        return

    if tool == "zoom":
        vs["zoom"] = st.slider("배율", 1.0, 8.0, step=0.25, key=_widget("zoom"))
        if st.button("원래 크기", use_container_width=True):
            _reset_view("zoom", "pan_x", "pan_y")
            st.rerun()

    elif tool == "pan":
        if vs["zoom"] <= 1.0:
            st.caption("확대한 상태에서만 이동할 수 있습니다.")
        vs["pan_x"] = st.slider("가로 위치", 0.0, 1.0, step=0.01, key=_widget("pan_x"))
        vs["pan_y"] = st.slider("세로 위치", 0.0, 1.0, step=0.01, key=_widget("pan_y"))
        if st.button("가운데로", use_container_width=True):
            _reset_view("pan_x", "pan_y")
            st.rerun()

    elif tool == "brightness":
        vs["brightness"] = st.slider("밝기", -100, 100, step=1, key=_widget("brightness"))
        if st.button("밝기 초기화", use_container_width=True):
            _reset_view("brightness")
            st.rerun()

    elif tool == "contrast":
        vs["contrast"] = st.slider("대비", 0.2, 3.0, step=0.05, key=_widget("contrast"))
        if st.button("대비 초기화", use_container_width=True):
            _reset_view("contrast")
            st.rerun()

    elif tool == "transform":
        c1, c2 = st.columns(2)
        if c1.button("↺ 90°", use_container_width=True):
            vs["rotation"] = (vs["rotation"] - 90) % 360
            st.rerun()
        if c2.button("↻ 90°", use_container_width=True):
            vs["rotation"] = (vs["rotation"] + 90) % 360
            st.rerun()
        if c1.button("↔ 좌우", use_container_width=True):
            vs["flip_h"] = not vs["flip_h"]
            st.rerun()
        if c2.button("↕ 상하", use_container_width=True):
            vs["flip_v"] = not vs["flip_v"]
            st.rerun()
        st.caption(f"회전 {vs['rotation']}° · 좌우 {'ON' if vs['flip_h'] else 'OFF'} · "
                   f"상하 {'ON' if vs['flip_v'] else 'OFF'}")
        if st.button("대칭/회전 초기화", use_container_width=True):
            _reset_view("rotation", "flip_h", "flip_v")
            st.rerun()

    elif tool == "window":
        preset = st.selectbox("Window 프리셋", WINDOW_PRESETS, key=_widget("window_preset"))
        vs["window_preset"] = preset
        if preset == "DICOM 기본값":
            vs["wc"], vs["ww"] = vs["default_wc"], vs["default_ww"]
        elif preset == "자동":
            vs["wc"], vs["ww"] = calc_auto_window(pixels)
        else:
            lo, hi = float(pixels.min()), float(pixels.max())
            hi = hi if hi > lo else lo + 1.0
            span = hi - lo
            vs["wc"] = float(min(max(vs["wc"], lo), hi))
            vs["ww"] = float(min(max(vs["ww"], 1.0), span * 2))
            vs["wc"] = st.slider("Window Center (L)", lo, hi, key=_widget("wc"))
            vs["ww"] = st.slider("Window Width (W)", 1.0, span * 2, key=_widget("ww"))
        vs["show_window_info"] = st.checkbox("W/L 값 표시", key=_widget("show_window_info"))
        st.caption(f"현재 W {vs['ww']:.0f} / L {vs['wc']:.0f}")

    elif tool in ("measure", "draw"):
        _render_point_tools(tool, study, pixels)


def _render_point_tools(tool: str, study: dict, pixels: np.ndarray) -> None:
    h, w = pixels.shape[:2]
    pts = st.session_state.get("pending_points", [])

    st.caption("두 점의 좌표(원본 영상 픽셀)를 입력하세요.")
    c1, c2 = st.columns(2)
    x1 = c1.number_input("x1", 0, w - 1, value=w // 3)
    y1 = c2.number_input("y1", 0, h - 1, value=h // 3)
    x2 = c1.number_input("x2", 0, w - 1, value=w // 2)
    y2 = c2.number_input("y2", 0, h - 1, value=h // 2)
    b1, b2 = st.columns(2)
    if b1.button("점 지정", use_container_width=True):
        st.session_state["pending_points"] = [(float(x1), float(y1)), (float(x2), float(y2))]
        st.rerun()
    if b2.button("점 초기화", use_container_width=True):
        st.session_state["pending_points"] = []
        st.rerun()
    st.caption(f"지정한 점: {len(pts)}/2  {pts if pts else ''}")

    length_mm = measure_distance(pts[0], pts[1], study.get("pixel_spacing")) if len(pts) == 2 else None
    points = [{"x": p[0], "y": p[1]} for p in pts[:2]]

    if tool == "measure":
        if len(pts) == 2:
            st.metric("거리", f"{length_mm:.1f} mm" if length_mm is not None else "-")
        memo = st.text_input("메모", key="measure_memo", placeholder="예) 결절 장경")
        if st.button("측정값 저장", type="primary", use_container_width=True, disabled=len(pts) < 2):
            handle_save_annotation(study["study_id"], {
                "type": "line", "points": points, "label": "measurement",
                "length_mm": length_mm, "memo": memo, "color": LABEL_COLORS["measurement"],
            })
    else:
        shape = st.selectbox("도형", list(SHAPES.keys()), format_func=SHAPES.get, key="draw_shape")
        label = st.selectbox(
            "병변 종류", [k for k in LESION_LABELS if k != "measurement"],
            format_func=LESION_LABELS.get, key="draw_label",
        )
        color = st.color_picker("색상", LABEL_COLORS.get(label, "#FF3B30"), key=f"draw_color_{label}")
        memo = st.text_input("메모", key="draw_memo", placeholder="예) 우상엽 결절 의심")
        if st.button("주석 저장", type="primary", use_container_width=True, disabled=len(pts) < 2):
            handle_save_annotation(study["study_id"], {
                "type": shape, "points": points, "label": label,
                "length_mm": length_mm if shape == "line" else None, "memo": memo, "color": color,
            })


def _render_viewer(study: dict, image_data: dict, annotations: list[dict], active_tool: str | None) -> None:
    vs = _vs()
    pending = st.session_state.get("pending_points", []) if active_tool in ("measure", "draw") else []

    # 처리 순서: Windowing → 밝기/대비 → 주석 그리기 → 대칭/회전 → 확대/이동
    image = apply_window(image_data["pixels"], vs["wc"], vs["ww"], image_data.get("invert", False))
    image = apply_brightness_contrast(image, vs["brightness"], vs["contrast"])
    if st.session_state.get("show_annotations", True):
        image = draw_annotations(image, annotations, pending)
    image = apply_transform(image, vs["flip_h"], vs["flip_v"], vs["rotation"])
    image = apply_zoom_pan(image, vs["zoom"], vs["pan_x"], vs["pan_y"])

    st.image(_to_displayable(image), use_container_width=True)

    h, w = image_data["pixels"].shape[:2]
    info = f"원본 {w}×{h}px · 배율 x{vs['zoom']:.2f} · 회전 {vs['rotation']}°"
    if vs["show_window_info"]:
        info = f"W {vs['ww']:.0f} / L {vs['wc']:.0f} · " + info
    st.caption(info)


def _render_annotation_list(study: dict, annotations: list[dict]) -> None:
    if not annotations:
        st.caption("저장된 주석이 없습니다.")
        return
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "번호": i + 1,
                    "도형": SHAPES.get(a.get("type"), a.get("type")),
                    "병변": LESION_LABELS.get(a.get("label"), a.get("label")),
                    "길이(mm)": a.get("length_mm"),
                    "메모": a.get("memo"),
                    "색": a.get("color"),
                }
                for i, a in enumerate(annotations)
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    index = c1.selectbox(
        "삭제할 주석", range(len(annotations)),
        format_func=lambda i: f"{i + 1}. {LESION_LABELS.get(annotations[i].get('label'), '')} "
                              f"{annotations[i].get('memo') or ''}",
    )
    if c2.button("삭제", use_container_width=True):
        handle_delete_annotation(study["study_id"], annotations[index]["annotation_id"])


def render_dicom_detail_ui() -> None:
    study = load_study(st.session_state.get("selected_study"))
    if study is None:
        st.error("검사를 찾을 수 없습니다.")
        return
    image_data = load_dicom_image(study.get("dcm_path"))
    annotations = load_annotations(study["study_id"]) or []
    _init_viewer_state(study["study_id"], image_data)
    pixels = image_data["pixels"]

    head_l, head_r = st.columns([4, 1], vertical_alignment="center")
    with head_l:
        st.markdown(
            f'<div class="detail-page-title">{study.get("patient_name")} · {study.get("study_date")} '
            f'<span class="status-badge">{STATUS_LABELS.get(study.get("status"), "")}</span></div>',
            unsafe_allow_html=True,
        )
    with head_r:
        if st.button("← 리스트로", use_container_width=True):
            handle_back_to_list()

    tool_col, viewer_col, info_col = st.columns([1.0, 2.6, 1.25], gap="medium")
    active_tool = st.session_state.get("active_tool")

    # 좌측: 도구 선택 영역
    with tool_col:
        with st.container(border=True):
            st.markdown('<div class="detail-heading">도구</div>', unsafe_allow_html=True)
            clicked_tool = None
            for label, tool_key in TOOLS:
                if st.button(label, use_container_width=True, key=f"tool_{tool_key}",
                             type="primary" if active_tool == tool_key else "secondary"):
                    clicked_tool = tool_key
            if clicked_tool:
                # 같은 버튼을 다시 누르면 선택 해제
                active_tool = None if active_tool == clicked_tool else clicked_tool
                st.session_state["active_tool"] = active_tool
                handle_select_tool(tool_name=clicked_tool)

        with st.container(border=True):
            st.markdown('<div class="detail-heading">옵션</div>', unsafe_allow_html=True)
            _render_tool_options(active_tool, study, pixels)

        with st.container(border=True):
            st.markdown('<div class="detail-heading">AI 추론</div>', unsafe_allow_html=True)
            conf = st.slider("신뢰도 기준", 0.05, 0.90, 0.25, 0.05, key="ai_conf",
                             help="낮추면 더 많이 찾지만 잘못 찾는 경우도 늘어납니다.")
            if st.button("폐렴 위치 찾기", type="primary", use_container_width=True, key="btn_ai_infer"):
                handle_ai_inference(study["study_id"], image_data, conf)

        st.checkbox("주석 표시", value=True, key="show_annotations")
        if st.button("보기 전체 초기화", use_container_width=True):
            _reset_view()
            st.session_state["pending_points"] = []
            st.rerun()

    # 중앙: 영상 표시 화면 + 주석 목록
    with viewer_col:
        with st.container(border=True):
            _render_viewer(study, image_data, annotations, active_tool)
        with st.expander("주석 목록", expanded=False):
            _render_annotation_list(study, annotations)

    # 우측: 환자 정보 / 판독문
    with info_col:
        with st.container(border=True):
            st.markdown('<div class="detail-heading">환자 정보</div>', unsafe_allow_html=True)
            spacing = study.get("pixel_spacing")
            rows = [
                ("환자 ID", study.get("patient_id")),
                ("이름", study.get("patient_name")),
                ("성별/나이", f"{study.get('patient_sex') or '-'} / {study.get('patient_age', '-')}세"),
                ("검사일", study.get("study_date")),
                ("모달리티", study.get("modality")),
                ("촬영 방향", study.get("view_position")),
                ("픽셀 간격", f"{spacing[0]} × {spacing[1]} mm" if spacing else None),
                ("등록자", study.get("registered_by_name")),
                ("검토자", study.get("reviewer_name")),
                ("상태", STATUS_LABELS.get(study.get("status"), study.get("status"))),
            ]
            html = "".join(f"<tr><th>{k}</th><td>{v if v not in (None, '') else '-'}</td></tr>" for k, v in rows)
            st.markdown(f'<table class="info-table">{html}</table>', unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown('<div class="detail-heading">판독문</div>', unsafe_allow_html=True)
            report_text = st.text_area(
                "판독문 작성",
                value=study.get("report") or "",
                height=220,
                placeholder="판독문을 입력하세요",
                label_visibility="collapsed",
                key=f"report_{study['study_id']}",
            )
            if st.button("저장", type="primary", use_container_width=True, key="btn_save_report"):
                handle_save_report(study_id=study["study_id"], report_text=report_text)

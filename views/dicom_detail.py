import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import pydicom
import streamlit as st
from PIL import Image
from firebase_admin import firestore

from firebase_db import get_db, get_user_names

# 영상 클릭으로 좌표를 받는 컴포넌트 (없으면 좌표를 숫자로 입력)
try:
    from streamlit_image_coordinates import streamlit_image_coordinates
except ImportError:
    streamlit_image_coordinates = None

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
MODEL_PATH = PROJECT_ROOT / "models" / "best.pt"
AI_LABEL = "pneumonia"   # ai추론 클래스 이름
CLICK_VIEW_WIDTH = 720   # 클릭 모드에서 영상을 보여줄 너비(px)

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
KST = timezone(timedelta(hours=9))

# 이력(history)에 기록하는 동작 종류
ACTION_LABELS = {
    "processing": "처리 설정 저장",
    "annotation_add": "주석 추가",
    "annotation_delete": "주석 삭제",
    "ai_inference": "AI 추론",
    "report": "판독문 저장",
}
# '처리 설정 저장' 때 기록하는 뷰어 값 (불러오기에도 사용)
PROCESSING_KEYS = ["window_preset", "wc", "ww", "brightness", "contrast",
                   "flip_h", "flip_v", "rotation", "zoom", "pan_x", "pan_y"]

VIEW_DEFAULTS = {
    "zoom": 1.0, "pan_x": 0.5, "pan_y": 0.5, "brightness": 0, "contrast": 1.0,
    "flip_h": False, "flip_v": False, "rotation": 0, "window_preset": "DICOM 기본값", "show_window_info": True,
}


# ==========================================
# 데이터 조회 함수
# ==========================================

def load_study(study_id: str | None) -> dict | None:
    """상세 화면에 띄울 검사 문서를 반환하는 함수입니다.

    1. Firestore studies/{study_id} 문서 조회 (없으면 None)
    2. 보기 권한 확인: 관리자이거나, 내 uid가 registered_by 또는 reviewer 인 경우만
    3. registered_by, reviewer(uid)를 이름으로 바꿔 "registered_by_name", "reviewer_name"으로 같이 반환
    4. 화면용 값: study_date("YYYY-MM-DD"), can_edit(주석·판독문 수정 가능 여부)
    """
    if not study_id:
        return None
    snap = get_db().collection("studies").document(study_id).get()
    if not snap.exists:
        return None
    study = {"study_id": snap.id, **(snap.to_dict() or {})}

    user = st.session_state.get("user") or {}
    is_admin = user.get("role") == "admin"
    if not is_admin and user.get("uid") not in (study.get("registered_by"), study.get("reviewer")):
        return None

    names = get_user_names()
    study["registered_by_name"] = names.get(study.get("registered_by"), "-")
    study["reviewer_name"] = names.get(study.get("reviewer"), "-")
    if isinstance(study.get("study_date"), datetime):
        study["study_date"] = study["study_date"].strftime("%Y-%m-%d")
    study["can_edit"] = is_admin or user.get("uid") == study.get("reviewer")
    return study


@st.cache_resource(show_spinner="DICOM 영상을 불러오는 중...", max_entries=8)
def _read_dicom_file(path: str, mtime: float) -> dict:
    """DICOM 파일 → 영상 데이터 (같은 파일은 다시 읽지 않음. mtime은 파일이 바뀌었는지 구분용)"""
    ds = pydicom.dcmread(path, force=True)
    pixels = ds.pixel_array

    # 여러 프레임 / 컬러 영상 대비
    if pixels.ndim == 4:                      # (프레임, 세로, 가로, RGB)
        pixels = pixels[pixels.shape[0] // 2]
    if pixels.ndim == 3:
        if int(ds.get("SamplesPerPixel", 1) or 1) == 3 and pixels.shape[-1] == 3:
            pixels = cv2.cvtColor(pixels.astype(np.uint8), cv2.COLOR_RGB2GRAY)
        else:                                 # (프레임, 세로, 가로)
            pixels = pixels[pixels.shape[0] // 2]

    pixels = pixels.astype(np.float32)
    slope = _first_float(ds.get("RescaleSlope")) or 1.0
    intercept = _first_float(ds.get("RescaleIntercept")) or 0.0
    pixels = pixels * slope + intercept

    center = _first_float(ds.get("WindowCenter"))
    width = _first_float(ds.get("WindowWidth"))
    if center is None or width is None or width <= 1:
        center, width = calc_auto_window(pixels)

    invert = str(ds.get("PhotometricInterpretation", "")).upper() == "MONOCHROME1"
    pixels.setflags(write=False)  # 캐시된 배열을 실수로 바꾸지 않도록
    return {"pixels": pixels, "window_center": float(center), "window_width": float(width), "invert": invert}


def _first_float(value) -> float | None:
    """'40' 또는 [40, 400] 같은 DICOM 값에서 첫 숫자를 float로"""
    if value is None:
        return None
    try:
        if not isinstance(value, (str, bytes, int, float)):
            value = list(value)[0]
        return float(value)
    except (TypeError, ValueError, IndexError):
        return None


def load_dicom_image(dcm_path: str) -> dict | None:
    """DICOM 파일을 읽어 영상 데이터를 반환하는 함수입니다.

    반환: {"pixels": 2차원 배열, "window_center": float, "window_width": float, "invert": bool}
    파일이 이 PC에 없으면 None
    """
    if not dcm_path:
        return None
    path = DATA_DIR / dcm_path
    if not path.exists():
        return None
    return _read_dicom_file(str(path), path.stat().st_mtime)


def load_annotations(study_id: str) -> list[dict]:
    """저장된 주석 목록을 반환하는 함수입니다.

    studies/{study_id}/annotations 전체를
    {"annotation_id", "type", "points", "label", "length_mm", "memo", "color"} 형태로 반환
    """
    docs = get_db().collection("studies").document(study_id).collection("annotations").stream()
    return [{"annotation_id": d.id, **(d.to_dict() or {})} for d in docs]


# ==========================================
# 영상 처리 함수
# 화면 처리 순서: Windowing → 밝기/대비 → 주석 그리기 → 대칭/회전 → 확대/이동
# ==========================================

def calc_auto_window(pixels: np.ndarray) -> tuple[float, float]:
    """픽셀값 분포(하위 1%, 상위 1%)로 Window Center/Width를 자동 계산"""
    step = max(1, int(max(pixels.shape[:2]) // 512))   # 큰 영상은 일부만 사용 (속도)
    lo, hi = np.percentile(pixels[::step, ::step], [1, 99])
    if hi <= lo:
        hi = lo + 1.0
    return float((lo + hi) / 2), float(hi - lo)


def apply_window(pixels: np.ndarray, center: float, width: float, invert: bool) -> np.ndarray:
    """Window Center/Width를 적용해 0~255 uint8 이미지로 변환"""
    width = max(float(width), 1e-3)
    low = float(center) - width / 2
    out = np.clip((pixels.astype(np.float32) - low) / width, 0.0, 1.0)
    if invert:  # MONOCHROME1: 값이 클수록 어둡게
        out = 1.0 - out
    return (out * 255 + 0.5).astype(np.uint8)


def apply_brightness_contrast(image: np.ndarray, brightness: int, contrast: float) -> np.ndarray:
    """밝기(-100~100)와 대비(0.2~3.0배) 적용. 대비는 중간 밝기(127.5)를 기준으로 늘리거나 줄인다."""
    if brightness == 0 and contrast == 1.0:
        return image
    out = (image.astype(np.float32) - 127.5) * float(contrast) + 127.5 + float(brightness)
    return np.clip(out, 0, 255).astype(np.uint8)


def _hex_to_bgr(color: str | None) -> tuple[int, int, int]:
    color = (color or "#FF3B30").lstrip("#")
    if len(color) != 6:
        return (48, 59, 255)
    r, g, b = int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)
    return (b, g, r)


def _put_text(img, text, org, color, scale, thickness):
    """검은 테두리가 있는 글자 (어떤 배경에서도 잘 보이도록)"""
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), thickness + 3, cv2.LINE_AA)
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, thickness, cv2.LINE_AA)


def draw_annotations(image: np.ndarray, annotations: list[dict], pending_points: list) -> np.ndarray:
    """저장된 주석과 작성 중인 점을 영상 위에 그려 RGB 이미지로 반환

    ※ 주석 좌표는 '원본 영상 픽셀 좌표'이므로 대칭/회전/확대보다 먼저 그린다.
    """
    bgr = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR) if image.ndim == 2 else image.copy()
    h, w = bgr.shape[:2]
    thick = max(2, round(max(w, h) / 350))
    scale = max(0.6, max(w, h) / 1100)

    for ann in annotations:
        pts = ann.get("points") or []
        if len(pts) < 2:
            continue
        p1 = (int(round(pts[0]["x"])), int(round(pts[0]["y"])))
        p2 = (int(round(pts[1]["x"])), int(round(pts[1]["y"])))
        color = _hex_to_bgr(ann.get("color"))
        kind = ann.get("type", "rect")

        if kind == "line":
            cv2.line(bgr, p1, p2, color, thick, cv2.LINE_AA)
            for p in (p1, p2):
                cv2.circle(bgr, p, thick * 2, color, -1, cv2.LINE_AA)
        elif kind == "ellipse":
            center = ((p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2)
            axes = (max(1, abs(p2[0] - p1[0]) // 2), max(1, abs(p2[1] - p1[1]) // 2))
            cv2.ellipse(bgr, center, axes, 0, 0, 360, color, thick, cv2.LINE_AA)
        elif kind == "arrow":
            cv2.arrowedLine(bgr, p1, p2, color, thick, cv2.LINE_AA, tipLength=0.15)
        else:
            cv2.rectangle(bgr, p1, p2, color, thick, cv2.LINE_AA)

        # 글자: 길이(mm) 또는 병변 이름 (OpenCV는 한글을 못 쓰므로 영어 이름만)
        if ann.get("length_mm") is not None:
            text = f"{ann['length_mm']:.1f} mm"
        elif kind == "line":
            text = f"{math.hypot(p2[0] - p1[0], p2[1] - p1[1]):.0f} px"
        else:
            name = LESION_LABELS.get(ann.get("label"), ann.get("label") or "")
            text = name.split("(")[-1].rstrip(")") if "(" in name else ann.get("label", "")
        if text:
            org = (min(p1[0], p2[0]), max(int(scale * 30), min(p1[1], p2[1]) - thick * 3))
            _put_text(bgr, text, org, color, scale, max(1, thick - 1))

    # 작성 중인 점 (노란색)
    yellow = (0, 230, 255)
    pend = [(int(round(p[0])), int(round(p[1]))) for p in (pending_points or [])]
    for p in pend:
        cv2.circle(bgr, p, thick * 3, yellow, -1, cv2.LINE_AA)
    if len(pend) >= 2:
        cv2.line(bgr, pend[0], pend[1], yellow, max(1, thick - 1), cv2.LINE_AA)

    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def apply_transform(image: np.ndarray, flip_h: bool, flip_v: bool, rotation: int) -> np.ndarray:
    """좌우/상하 대칭을 먼저 적용한 뒤 시계 방향으로 rotation(0/90/180/270)도 회전"""
    if flip_h:
        image = cv2.flip(image, 1)
    if flip_v:
        image = cv2.flip(image, 0)
    r = rotation % 360
    if r == 90:
        image = cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
    elif r == 180:
        image = cv2.rotate(image, cv2.ROTATE_180)
    elif r == 270:
        image = cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return image


def _crop_box(w: int, h: int, zoom: float, pan_x: float, pan_y: float) -> tuple[int, int, int, int]:
    """확대/이동 시 잘라낼 영역 (x0, y0, 너비, 높이)"""
    zoom = max(1.0, float(zoom))
    cw, ch = max(1, int(round(w / zoom))), max(1, int(round(h / zoom)))
    x0 = min(max(0, int(round(pan_x * w - cw / 2))), w - cw)
    y0 = min(max(0, int(round(pan_y * h - ch / 2))), h - ch)
    return x0, y0, cw, ch


def apply_zoom_pan(image: np.ndarray, zoom: float, pan_x: float, pan_y: float) -> np.ndarray:
    """확대(zoom배)와 화면 이동(pan_x, pan_y: 0~1 비율) 적용"""
    h, w = image.shape[:2]
    x0, y0, cw, ch = _crop_box(w, h, zoom, pan_x, pan_y)
    return image[y0:y0 + ch, x0:x0 + cw]


def _to_original_point(x: float, y: float, w: int, h: int, flip_h: bool, flip_v: bool, rotation: int):
    """대칭/회전된 영상의 좌표 → 원본 영상 좌표 (w, h는 원본 크기)"""
    r = rotation % 360
    if r == 90:
        ox, oy = y, (h - 1) - x
    elif r == 180:
        ox, oy = (w - 1) - x, (h - 1) - y
    elif r == 270:
        ox, oy = (w - 1) - y, x
    else:
        ox, oy = x, y
    if flip_v:
        oy = (h - 1) - oy
    if flip_h:
        ox = (w - 1) - ox
    return min(max(0.0, ox), w - 1), min(max(0.0, oy), h - 1)


def measure_distance(p1: tuple, p2: tuple, pixel_spacing: list | None) -> float | None:
    """두 점 사이의 길이(mm). pixel_spacing = [세로 간격, 가로 간격]. 없으면 None"""
    if not pixel_spacing or len(pixel_spacing) < 2:
        return None
    dx, dy = float(p2[0]) - float(p1[0]), float(p2[1]) - float(p1[1])
    return math.hypot(dx * float(pixel_spacing[1]), dy * float(pixel_spacing[0]))


# ==========================================
# 이력(history) 저장 / 조회
# studies/{study_id}/history/{history_id}
#   action, detail(dict), actor_uid, actor_name, at
# ==========================================

def _history_doc(action: str, detail: dict) -> dict:
    """이력 문서 내용 (누가, 언제, 무엇을, 어떤 설정으로)"""
    user = st.session_state.get("user") or {}
    return {
        "action": action,
        "detail": detail,
        "actor_uid": user.get("uid"),
        "actor_name": user.get("display_name") or user.get("email") or "-",
        "at": firestore.SERVER_TIMESTAMP,
    }


def log_history(study_id: str, action: str, detail: dict, batch=None) -> None:
    """이력 1건 기록. batch를 넘기면 다른 저장과 '함께 성공하거나 함께 실패'하도록 묶는다."""
    ref = get_db().collection("studies").document(study_id).collection("history").document()
    if batch is not None:
        batch.set(ref, _history_doc(action, detail))
    else:
        ref.set(_history_doc(action, detail))


def load_history(study_id: str, limit: int = 50) -> list[dict]:
    """최근 이력 (최신순)"""
    query = (
        get_db().collection("studies").document(study_id).collection("history")
        .order_by("at", direction=firestore.Query.DESCENDING).limit(limit)
    )
    return [{"history_id": d.id, **(d.to_dict() or {})} for d in query.stream()]


def _format_time(value) -> str:
    if isinstance(value, datetime):
        return value.astimezone(KST).strftime("%Y-%m-%d %H:%M")
    return "-"


def _history_summary(h: dict) -> str:
    """이력 1건을 한 줄로 요약"""
    d = h.get("detail") or {}
    action = h.get("action")
    if action == "processing":
        parts = [f"W {d.get('ww', 0):.0f} / L {d.get('wc', 0):.0f} ({d.get('window_preset', '-')})"]
        if d.get("brightness"):
            parts.append(f"밝기 {d['brightness']:+d}")
        if d.get("contrast", 1.0) != 1.0:
            parts.append(f"대비 ×{d['contrast']:.2f}")
        if d.get("rotation"):
            parts.append(f"회전 {d['rotation']}°")
        if d.get("flip_h") or d.get("flip_v"):
            parts.append("대칭 " + "/".join(x for x, on in (("좌우", d.get("flip_h")), ("상하", d.get("flip_v"))) if on))
        if d.get("zoom", 1.0) != 1.0:
            parts.append(f"배율 ×{d['zoom']:.2f}")
        if d.get("memo"):
            parts.append(f"메모: {d['memo']}")
        return " · ".join(parts)
    if action in ("annotation_add", "annotation_delete"):
        text = LESION_LABELS.get(d.get("label"), d.get("label") or "")
        if d.get("length_mm") is not None:
            text += f" {d['length_mm']:.1f} mm"
        return text
    if action == "ai_inference":
        return f"모델 {d.get('model', '-')} · 신뢰도 기준 {d.get('conf', 0):.2f} · 박스 {d.get('boxes', 0)}개"
    if action == "report":
        status = f"{STATUS_LABELS.get(d.get('status_before'), '-')} → {STATUS_LABELS.get(d.get('status_after'), '-')}"
        return status
    return ""


# ==========================================
# 동작 함수
# ==========================================

def handle_select_tool(tool_name: str) -> None:
    """좌측 도구 버튼 클릭 시 호출: 작성 중이던 점 초기화"""
    st.session_state["pending_points"] = []


def save_annotation(study_id: str, annotation: dict, log: bool = True) -> str:
    """주석 1개를 Firestore에 저장하고 새 주석 ID를 반환 (rerun 없음 → 여러 개 연속 저장 가능)

    1. studies/{study_id}/annotations 에 문서 추가
    2. 검사 status가 "registered"(판독 대기)면 "in_review"(판독 중)로 변경
    3. (log=True) 이력 기록
    → 1~3을 batch로 묶어서 주석은 저장됐는데 이력은 없는 상황이 생기지 않게 한다.
    """
    db = get_db()
    study_ref = db.collection("studies").document(study_id)

    # Firestore에 저장할 수 있는 기본 자료형(float, str, None)으로 정리
    data = {
        "type": annotation["type"],
        "points": [{"x": float(p["x"]), "y": float(p["y"])} for p in annotation["points"]],
        "label": annotation["label"],
        "length_mm": float(annotation["length_mm"]) if annotation.get("length_mm") is not None else None,
        "memo": annotation.get("memo", ""),
        "color": annotation.get("color", "#FF3B30"),
    }
    ann_ref = study_ref.collection("annotations").document()
    batch = db.batch()
    batch.set(ann_ref, data)

    study = study_ref.get().to_dict() or {}
    if study.get("status") == "registered":
        batch.update(study_ref, {"status": "in_review"})

    if log:
        log_history(study_id, "annotation_add", {
            "annotation_id": ann_ref.id, "type": data["type"], "label": data["label"],
            "length_mm": data["length_mm"], "points": data["points"],
        }, batch=batch)
    batch.commit()
    return ann_ref.id


def handle_save_annotation(study_id: str, annotation: dict) -> None:
    """'측정값 저장' 또는 '주석 저장' 버튼 클릭 시 호출"""
    try:
        save_annotation(study_id, annotation)
    except Exception as e:
        st.error(f"주석 저장 중 오류가 발생했습니다: {e}")
        return

    st.session_state["pending_points"] = []
    st.toast("주석을 저장했습니다.")
    st.rerun()


def handle_delete_annotation(study_id: str, annotation_id: str) -> None:
    """주석 목록의 '삭제' 버튼 클릭 시 호출"""
    try:
        db = get_db()
        ann_ref = db.collection("studies").document(study_id).collection("annotations").document(annotation_id)
        old = ann_ref.get().to_dict() or {}
        batch = db.batch()
        batch.delete(ann_ref)
        log_history(study_id, "annotation_delete", {
            "annotation_id": annotation_id, "type": old.get("type"), "label": old.get("label"),
            "length_mm": old.get("length_mm"), "points": old.get("points"),
        }, batch=batch)
        batch.commit()
    except Exception as e:
        st.error(f"주석을 삭제하지 못했습니다: {e}")
        return
    st.toast("주석을 삭제했습니다.")
    st.rerun()


def handle_save_report(study_id: str, report_text: str) -> None:
    """판독문 '저장' 버튼 클릭 시 호출

    1. 권한 확인: 배정된 검토자(reviewer == 내 uid) 또는 관리자만
    2. 내용이 비어 있으면 오류
    3. studies/{study_id} 문서에 {"report": ..., "status": "reviewed"} 저장
    """
    user = st.session_state.get("user") or {}
    try:
        ref = get_db().collection("studies").document(study_id)
        study = ref.get().to_dict() or {}
        if user.get("role") != "admin" and user.get("uid") != study.get("reviewer"):
            st.error("판독문은 배정된 검토자만 작성할 수 있습니다.")
            return
        if not report_text.strip():
            st.error("판독문 내용을 입력하세요.")
            return
        batch = get_db().batch()
        batch.update(ref, {"report": report_text.strip(), "status": "reviewed"})
        log_history(study_id, "report", {
            "text": report_text.strip(),            # 그 시점의 판독문 (이전 판독문 다시 보기용)
            "status_before": study.get("status"),
            "status_after": "reviewed",
        }, batch=batch)
        batch.commit()
    except Exception as e:
        st.error(f"판독문을 저장하지 못했습니다: {e}")
        return
    st.toast("판독문을 저장했습니다.")
    st.rerun()


def handle_save_processing(study_id: str, memo: str = "") -> None:
    """'처리 설정 저장' 버튼: 지금 뷰어의 처리 설정(알고리즘·파라미터)을 이력으로 남긴다."""
    detail = {k: _vs()[k] for k in PROCESSING_KEYS}
    detail["wc"], detail["ww"] = float(detail["wc"]), float(detail["ww"])
    detail["memo"] = memo.strip()
    try:
        log_history(study_id, "processing", detail)
    except Exception as e:
        st.error(f"처리 설정을 저장하지 못했습니다: {e}")
        return
    st.toast("처리 설정을 이력에 저장했습니다.")
    st.rerun()


def handle_restore_processing(detail: dict) -> None:
    """이력의 '불러오기' 버튼: 저장해 둔 처리 설정을 뷰어에 다시 적용한다."""
    for k in PROCESSING_KEYS:
        if k in detail:
            _vs()[k] = detail[k]
            st.session_state.pop(f"vw_{k}", None)   # 위젯 값도 새 값으로 다시 채워지도록
    st.session_state.pop("vw_wc", None)
    st.session_state.pop("vw_ww", None)
    st.toast("저장된 처리 설정을 불러왔습니다.")
    st.rerun()


def handle_back_to_list() -> None:
    """'← 리스트로' 버튼 클릭 시 호출"""
    st.session_state["page"] = "list"
    st.rerun()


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
    """
    image = apply_window(
        image_data["pixels"], image_data["window_center"], image_data["window_width"], image_data.get("invert", False)
    )
    image = np.stack([image] * 3, axis=-1)  # 흑백 → 3채널 (YOLO 입력)

    result = load_ai_model().predict(image, imgsz=640, conf=conf, verbose=False)[0]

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
    """'폐렴 위치 찾기' 버튼 클릭 시 호출: 이전 AI 주석을 지우고 새 결과를 사각형 주석으로 저장"""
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

    try:
        # 버튼을 여러 번 눌러도 결과가 쌓이지 않도록 이전 AI 주석 삭제
        ann_col = get_db().collection("studies").document(study_id).collection("annotations")
        for d in ann_col.stream():
            data = d.to_dict() or {}
            if data.get("label") == AI_LABEL and str(data.get("memo", "")).startswith("AI 추론"):
                d.reference.delete()
        for ann in annotations:
            save_annotation(study_id, ann, log=False)
        log_history(study_id, "ai_inference", {
            "model": MODEL_PATH.name, "conf": float(conf), "imgsz": 640, "boxes": len(annotations),
            "results": [{"points": a["points"], "memo": a["memo"]} for a in annotations],
        })
    except Exception as e:
        st.error(f"주석 저장 중 오류가 발생했습니다: {e}")
        return

    if annotations:
        st.toast(f"AI 주석 {len(annotations)}개를 추가했습니다.")
    else:
        st.toast("폐렴 의심 부위를 찾지 못했습니다. 신뢰도 기준을 낮춰 보세요.")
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
    st.session_state["last_click"] = None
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
    """st.image로 보여줄 수 있게 0~255 uint8로 맞춘다."""
    if image.dtype == np.uint8:
        return image
    lo, hi = float(image.min()), float(image.max())
    return ((image - lo) / max(hi - lo, 1e-6) * 255).astype(np.uint8)


def _add_point(x: float, y: float) -> None:
    pts = list(st.session_state.get("pending_points", []))
    if len(pts) >= 2:  # 세 번째 클릭이면 새로 시작
        pts = []
    pts.append((round(float(x), 1), round(float(y), 1)))
    st.session_state["pending_points"] = pts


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

    if streamlit_image_coordinates is not None:
        st.caption("영상에서 두 점을 차례로 클릭하세요.")
    with st.expander("좌표 직접 입력", expanded=streamlit_image_coordinates is None):
        c1, c2 = st.columns(2)
        x1 = c1.number_input("x1", 0, w - 1, value=w // 3)
        y1 = c2.number_input("y1", 0, h - 1, value=h // 3)
        x2 = c1.number_input("x2", 0, w - 1, value=w // 2)
        y2 = c2.number_input("y2", 0, h - 1, value=h // 2)
        if st.button("점 지정", use_container_width=True):
            st.session_state["pending_points"] = [(float(x1), float(y1)), (float(x2), float(y2))]
            st.rerun()

    if st.button("점 초기화", use_container_width=True):
        st.session_state["pending_points"] = []
        st.rerun()
    st.caption(f"지정한 점: {len(pts)}/2")

    length_mm = measure_distance(pts[0], pts[1], study.get("pixel_spacing")) if len(pts) == 2 else None
    points = [{"x": p[0], "y": p[1]} for p in pts[:2]]

    if tool == "measure" and len(pts) == 2:
        if length_mm is not None:
            st.metric("거리", f"{length_mm:.1f} mm")
        else:
            st.metric("거리", f"{math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]):.0f} px")
            st.caption("PixelSpacing 정보가 없어 픽셀 단위로 표시합니다.")

    if not study.get("can_edit"):
        st.caption("주석 저장은 배정된 검토자만 할 수 있습니다.")
        return

    if tool == "measure":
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
    h, w = image_data["pixels"].shape[:2]

    # 처리 순서: Windowing → 밝기/대비 → 주석 그리기 → 대칭/회전 → 확대/이동
    image = apply_window(image_data["pixels"], vs["wc"], vs["ww"], image_data.get("invert", False))
    image = apply_brightness_contrast(image, vs["brightness"], vs["contrast"])
    if st.session_state.get("show_annotations", True):
        image = draw_annotations(image, annotations, pending)
    image = apply_transform(image, vs["flip_h"], vs["flip_v"], vs["rotation"])
    th, tw = image.shape[:2]                                  # 대칭/회전 후 크기
    x0, y0, cw, ch = _crop_box(tw, th, vs["zoom"], vs["pan_x"], vs["pan_y"])
    image = _to_displayable(apply_zoom_pan(image, vs["zoom"], vs["pan_x"], vs["pan_y"]))

    if st.session_state.get("compare_mode"):
        # 비교 보기: 원본(DICOM 기본 Window, 처리·주석 없음)과 처리 결과를 같은 위치·배율로 나란히
        original = apply_window(image_data["pixels"], vs["default_wc"], vs["default_ww"], image_data.get("invert", False))
        original = apply_transform(original, vs["flip_h"], vs["flip_v"], vs["rotation"])
        original = _to_displayable(apply_zoom_pan(original, vs["zoom"], vs["pan_x"], vs["pan_y"]))
        c1, c2 = st.columns(2)
        with c1:
            st.image(original, use_container_width=True)
            st.markdown(f'<div class="compare-label">원본 · W {vs["default_ww"]:.0f} / L {vs["default_wc"]:.0f}</div>',
                        unsafe_allow_html=True)
        with c2:
            st.image(image, use_container_width=True)
            changes = [f"W {vs['ww']:.0f} / L {vs['wc']:.0f}"]
            if vs["brightness"]:
                changes.append(f"밝기 {vs['brightness']:+d}")
            if vs["contrast"] != 1.0:
                changes.append(f"대비 ×{vs['contrast']:.2f}")
            st.markdown(f'<div class="compare-label processed">처리 결과 · {" · ".join(changes)}</div>',
                        unsafe_allow_html=True)
        if active_tool in ("measure", "draw"):
            st.caption("비교 보기에서는 영상 클릭으로 점을 찍을 수 없습니다. 비교 보기를 끄거나 좌표를 직접 입력하세요.")
    elif active_tool in ("measure", "draw") and streamlit_image_coordinates is not None:
        # 클릭 모드: 클릭한 화면 좌표 → 잘라낸 영역 → 회전 전 → 원본 좌표
        disp_h = int(round(image.shape[0] * CLICK_VIEW_WIDTH / image.shape[1]))
        disp = cv2.resize(image, (CLICK_VIEW_WIDTH, disp_h), interpolation=cv2.INTER_AREA)
        click = streamlit_image_coordinates(Image.fromarray(disp), key=f"click_{study['study_id']}")
        if click:
            signature = (click.get("x"), click.get("y"), click.get("unix_time"))
            if signature != st.session_state.get("last_click"):
                st.session_state["last_click"] = signature
                shown_w = click.get("width") or CLICK_VIEW_WIDTH
                shown_h = click.get("height") or disp_h
                tx = x0 + click["x"] * cw / shown_w
                ty = y0 + click["y"] * ch / shown_h
                _add_point(*_to_original_point(tx, ty, w, h, vs["flip_h"], vs["flip_v"], vs["rotation"]))
                st.rerun()
    else:
        st.image(image, use_container_width=True)

    info = f"원본 {w}×{h}px · 배율 ×{vs['zoom']:.2f} · 회전 {vs['rotation']}°"
    if vs["show_window_info"]:
        info = f"W {vs['ww']:.0f} / L {vs['wc']:.0f} · " + info
    st.markdown(f'<div class="viewer-info">{info}</div>', unsafe_allow_html=True)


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
                    "길이(mm)": round(a["length_mm"], 1) if a.get("length_mm") is not None else None,
                    "메모": a.get("memo"),
                }
                for i, a in enumerate(annotations)
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )
    if not study.get("can_edit"):
        return
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    index = c1.selectbox(
        "삭제할 주석", range(len(annotations)),
        format_func=lambda i: f"{i + 1}. {LESION_LABELS.get(annotations[i].get('label'), '')} "
                              f"{annotations[i].get('memo') or ''}",
    )
    if c2.button("삭제", use_container_width=True):
        handle_delete_annotation(study["study_id"], annotations[index]["annotation_id"])


def _render_history(study: dict) -> None:
    try:
        history = load_history(study["study_id"])
    except Exception as e:
        st.error(f"이력을 불러오지 못했습니다: {e}")
        return
    if not history:
        st.caption("아직 기록된 이력이 없습니다.")
        return

    action_filter = st.selectbox(
        "종류", ["전체"] + list(ACTION_LABELS.keys()),
        format_func=lambda k: k if k == "전체" else ACTION_LABELS[k],
        key="history_filter", label_visibility="collapsed",
    )
    shown = [h for h in history if action_filter == "전체" or h.get("action") == action_filter]
    with st.container(height=320, border=False):
        for h in shown:
            action = h.get("action")
            st.markdown(
                f'<div class="history-item"><span class="history-action">{ACTION_LABELS.get(action, action)}</span>'
                f'<span class="history-meta">{h.get("actor_name", "-")} · {_format_time(h.get("at"))}</span>'
                f'<div class="history-summary">{_history_summary(h)}</div></div>',
                unsafe_allow_html=True,
            )
            detail = h.get("detail") or {}
            if action == "processing":
                if st.button("이 설정 불러오기", key=f"restore_{h['history_id']}", type="tertiary"):
                    handle_restore_processing(detail)
            elif action == "report" and detail.get("text"):
                with st.expander("판독문 내용"):
                    st.text(detail["text"])
        if not shown:
            st.caption("해당 종류의 이력이 없습니다.")


def render_dicom_detail_ui() -> None:
    try:
        study = load_study(st.session_state.get("selected_study"))
    except Exception as e:
        st.error(f"검사 정보를 불러오지 못했습니다: {e}")
        return
    if study is None:
        st.warning("검사를 찾을 수 없거나 볼 권한이 없습니다. 영상 리스트에서 검사를 선택하세요.")
        if st.button("← 리스트로"):
            handle_back_to_list()
        return

    try:
        image_data = load_dicom_image(study.get("dcm_path"))
    except Exception as e:
        st.error(f"DICOM 파일을 읽지 못했습니다: {e}")
        return
    if image_data is None:
        st.error(f"이 PC에 DICOM 파일이 없습니다: data/{study.get('dcm_path')}  "
                 "(다른 팀원이 등록한 검사라면 같은 파일을 이 위치에 넣어 주세요)")
        if st.button("← 리스트로"):
            handle_back_to_list()
        return

    annotations = load_annotations(study["study_id"]) or []
    _init_viewer_state(study["study_id"], image_data)
    pixels = image_data["pixels"]
    can_edit = study.get("can_edit", False)

    head_l, head_r = st.columns([5, 1], vertical_alignment="center")
    with head_l:
        status = study.get("status")
        st.markdown(
            f'<div class="detail-page-title">{study.get("patient_name")}'
            f'<span class="status-badge status-{status}">{STATUS_LABELS.get(status, "")}</span></div>'
            f'<div class="page-subtitle">{study.get("patient_id")} · {study.get("study_date")} · '
            f'{study.get("modality") or "-"} {study.get("view_position") or ""}</div>',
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
            for label, tool_key in TOOLS:
                if st.button(label, use_container_width=True, key=f"tool_{tool_key}",
                             type="primary" if active_tool == tool_key else "secondary"):
                    # 같은 버튼을 다시 누르면 선택 해제
                    st.session_state["active_tool"] = None if active_tool == tool_key else tool_key
                    handle_select_tool(tool_name=tool_key)
                    st.rerun()

        with st.container(border=True):
            st.markdown('<div class="detail-heading">옵션</div>', unsafe_allow_html=True)
            _render_tool_options(active_tool, study, pixels)

        with st.container(border=True):
            st.markdown('<div class="detail-heading">🤖 AI 추론</div>', unsafe_allow_html=True)
            conf = st.slider("신뢰도 기준", 0.05, 0.90, 0.25, 0.05, key="ai_conf",
                             help="낮추면 더 많이 찾지만 잘못 찾는 경우도 늘어납니다.")
            if st.button("폐렴 위치 찾기", type="primary", use_container_width=True, key="btn_ai_infer",
                         disabled=not can_edit):
                handle_ai_inference(study["study_id"], image_data, conf)
            if not can_edit:
                st.caption("배정된 검토자만 사용할 수 있습니다.")

        st.checkbox("주석 표시", value=True, key="show_annotations")
        if st.button("보기 전체 초기화", use_container_width=True):
            _reset_view()
            st.session_state["pending_points"] = []
            st.rerun()

    # 중앙: 영상 표시 화면 + 주석 목록
    with viewer_col:
        with st.container(border=True):
            bar1, bar2, bar3 = st.columns([1.2, 2, 1.1], vertical_alignment="center")
            with bar1:
                st.toggle("원본과 비교", key="compare_mode")
            with bar2:
                processing_memo = st.text_input("설정 메모", key="processing_memo", label_visibility="collapsed",
                                                placeholder="처리 설정 메모 (선택)")
            with bar3:
                if st.button("💾 처리 설정 저장", use_container_width=True, key="btn_save_processing",
                             disabled=not can_edit, help="지금의 Window·밝기·대비·회전·배율을 이력에 남깁니다."):
                    handle_save_processing(study["study_id"], processing_memo)
            _render_viewer(study, image_data, annotations, active_tool)
        with st.expander(f"주석 목록 ({len(annotations)}개)", expanded=False):
            _render_annotation_list(study, annotations)

    # 우측: 환자 정보 / 판독문
    with info_col:
        with st.container(border=True):
            st.markdown('<div class="detail-heading">환자 정보</div>', unsafe_allow_html=True)
            spacing = study.get("pixel_spacing")
            age = study.get("patient_age")
            rows = [
                ("환자 ID", study.get("patient_id")),
                ("이름", study.get("patient_name")),
                ("성별/나이", f"{study.get('patient_sex') or '-'} / {f'{age}세' if age is not None else '-'}"),
                ("검사일", study.get("study_date")),
                ("모달리티", study.get("modality")),
                ("촬영 방향", study.get("view_position")),
                ("픽셀 간격", f"{spacing[0]:.3f} × {spacing[1]:.3f} mm" if spacing else None),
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
                height=240,
                placeholder="판독문을 입력하세요" if can_edit else "작성된 판독문이 없습니다.",
                label_visibility="collapsed",
                disabled=not can_edit,
                key=f"report_{study['study_id']}",
            )
            if can_edit:
                if st.button("저장", type="primary", use_container_width=True, key="btn_save_report"):
                    handle_save_report(study_id=study["study_id"], report_text=report_text)
            else:
                st.caption("판독문은 배정된 검토자만 작성할 수 있습니다.")

        with st.container(border=True):
            st.markdown('<div class="detail-heading">검토 이력</div>', unsafe_allow_html=True)
            _render_history(study)

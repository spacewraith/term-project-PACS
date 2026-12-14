from datetime import date, datetime

import cv2
import numpy as np
import pandas as pd
import streamlit as st
from google.cloud.firestore_v1.base_query import FieldFilter

from firebase_db import get_db, get_user_names
from views.dicom_detail import apply_window, load_dicom_image

TABLE_COLUMNS = ["환자id", "환자 이름", "성별/나이", "검사일", "모달리티", "촬영 방향", "상태"]
STATUS_LABELS = {"registered": "판독 대기", "in_review": "판독 중", "reviewed": "판독 완료"}
ALL = "전체"

# ==========================================
# 동작 함수
# ==========================================

def _to_date(value):
    """Firestore 타임스탬프 / 문자열 → date (없으면 None)"""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and len(value) >= 10:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def load_dicom_records(filters: dict | None = None) -> pd.DataFrame:
    """DICOM 검사 목록을 조회해 DataFrame으로 반환하는 함수입니다.

    1. 로그인한 사용자의 역할에 맞게 Firestore studies 조회
       - 등록자: registered_by == 내 uid / 검토자: reviewer == 내 uid / 관리자: 전체
    2. filters 조건으로 필터링 (pandas)
    3. 검사일 최신순 정렬
    4. 표 컬럼 + study_id(상세 화면 이동용)를 가진 DataFrame 반환
    """
    empty = pd.DataFrame(columns=TABLE_COLUMNS + ["study_id"])
    user = st.session_state.get("user")
    if not user:
        return empty

    col = get_db().collection("studies")
    field = {"registrar": "registered_by", "reviewer": "reviewer"}.get(user.get("role"))
    query = col if field is None else col.where(filter=FieldFilter(field, "==", user["uid"]))

    studies = {}
    rows = []
    for d in query.stream():
        s = {"study_id": d.id, **(d.to_dict() or {})}
        studies[d.id] = s
        study_date = _to_date(s.get("study_date"))
        age = s.get("patient_age")
        rows.append(
            {
                "환자id": s.get("patient_id", "-"),
                "환자 이름": s.get("patient_name", "-"),
                "성별/나이": f"{s.get('patient_sex') or '-'} / {f'{age}세' if age is not None else '-'}",
                "검사일": study_date.isoformat() if study_date else "-",
                "모달리티": s.get("modality") or "-",
                "촬영 방향": s.get("view_position") or "-",
                "상태": STATUS_LABELS.get(s.get("status"), s.get("status") or "-"),
                "study_id": d.id,
                "_date": study_date,
                "_status": s.get("status"),
            }
        )
    # 다른 함수(미리보기, 정보 표시)에서 다시 조회하지 않도록 저장
    st.session_state["studies_by_id"] = studies

    if not rows:
        return empty
    df = pd.DataFrame(rows)

    f = filters or {}
    if f.get("patient_name"):
        df = df[df["환자 이름"].str.contains(f["patient_name"], case=False, na=False, regex=False)]
    if f.get("start_date"):
        df = df[df["_date"].apply(lambda d: d is not None and d >= f["start_date"]).astype(bool)]
    if f.get("end_date"):
        df = df[df["_date"].apply(lambda d: d is not None and d <= f["end_date"]).astype(bool)]
    if f.get("modality"):
        df = df[df["모달리티"] == f["modality"]]
    if f.get("view_position"):
        df = df[df["촬영 방향"] == f["view_position"]]
    if f.get("status"):
        df = df[df["_status"] == f["status"]]

    return df.sort_values("_date", ascending=False, na_position="last").reset_index(drop=True)


def handle_apply_filter(
    patient_name: str,
    start_date,
    end_date,
    modality: str,
    view_position: str,
    status: str,
) -> None:
    """필터 모달의 '결정' 버튼 클릭 시 호출: 조건 저장 후 리스트 갱신 ("전체"는 None)"""
    st.session_state["filter_conditions"] = {
        "patient_name": patient_name.strip(),
        "start_date": start_date,
        "end_date": end_date,
        "modality": None if modality == ALL else modality,
        "view_position": None if view_position == ALL else view_position,
        "status": None if status == ALL else status,
    }
    st.rerun()


def handle_reset_filter() -> None:
    """필터 모달의 '초기화' 버튼 클릭 시 호출"""
    st.session_state["filter_conditions"] = {}
    st.rerun()


@st.cache_data(show_spinner=False, max_entries=64)
def _make_thumbnail(dcm_path: str, size: int = 512) -> np.ndarray | None:
    image_data = load_dicom_image(dcm_path)
    if image_data is None:
        return None
    img = apply_window(
        image_data["pixels"], image_data["window_center"], image_data["window_width"], image_data["invert"]
    )
    h, w = img.shape[:2]
    scale = size / max(h, w)
    if scale < 1:
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return img


def load_preview_image(study_id: str):
    """미리보기 영역에 띄울 섬네일 이미지를 반환 (파일이 없으면 None)"""
    study = st.session_state.get("studies_by_id", {}).get(study_id)
    if study is None:
        snap = get_db().collection("studies").document(study_id).get()
        study = snap.to_dict() if snap.exists else {}
    return _make_thumbnail(study.get("dcm_path", ""))


def load_study_info(study_id: str) -> dict:
    """정보 표시 영역에 보여줄 검사 정보 (registered_by, reviewer는 이름으로 바꿔서 반환)"""
    study = st.session_state.get("studies_by_id", {}).get(study_id)
    if study is None:
        snap = get_db().collection("studies").document(study_id).get()
        study = snap.to_dict() if snap.exists else {}
    names = get_user_names()
    study_date = _to_date(study.get("study_date"))
    return {
        "patient_name": study.get("patient_name"),
        "patient_id": study.get("patient_id"),
        "patient_sex": study.get("patient_sex"),
        "patient_age": study.get("patient_age"),
        "study_date": study_date.isoformat() if study_date else "-",
        "modality": study.get("modality"),
        "view_position": study.get("view_position"),
        "registered_by": names.get(study.get("registered_by"), "-"),
        "reviewer": names.get(study.get("reviewer"), "-"),
        "status": study.get("status"),
        "report": study.get("report"),
    }


def handle_open_detail(study_id: str) -> None:
    """'상세 보기' 버튼 클릭 시 호출"""
    st.session_state["selected_study"] = study_id
    st.session_state["page"] = "detail"
    st.rerun()


# ==========================================
# UI 외형 렌더링
# ==========================================

def _index_of(options: list, value) -> int:
    return options.index(value) if value in options else 0


@st.dialog("리스트 필터")
def _filter_modal_ui() -> None:
    cur = st.session_state.get("filter_conditions") or {}

    patient_name = st.text_input("환자 이름", value=cur.get("patient_name", ""),
                                 placeholder="환자 이름 (일부만 입력 가능)")

    use_date = st.checkbox("검사일 기간으로 찾기", value=bool(cur.get("start_date")))
    start_date = end_date = None
    if use_date:
        d_start_col, d_tilde_col, d_end_col = st.columns([2.2, 0.3, 2.2], vertical_alignment="center")
        with d_start_col:
            start_date = st.date_input(
                "검사일 시작", value=cur.get("start_date") or date.today().replace(day=1),
                label_visibility="collapsed",
            )
        with d_tilde_col:
            st.markdown("<div style='text-align:center; font-weight:700;'>~</div>", unsafe_allow_html=True)
        with d_end_col:
            end_date = st.date_input("검사일 종료", value=cur.get("end_date") or date.today(),
                                     label_visibility="collapsed")

    mod_options = [ALL, "CR", "DX"]
    view_options = [ALL, "PA", "AP", "LATERAL"]
    status_options = [ALL] + list(STATUS_LABELS.keys())
    mod_col, view_col, status_col = st.columns(3)
    with mod_col:
        modality = st.selectbox("모달리티", options=mod_options, index=_index_of(mod_options, cur.get("modality")))
    with view_col:
        view_position = st.selectbox("촬영 방향", options=view_options,
                                     index=_index_of(view_options, cur.get("view_position")))
    with status_col:
        status = st.selectbox(
            "상태", options=status_options, index=_index_of(status_options, cur.get("status")),
            format_func=lambda k: STATUS_LABELS.get(k, k),
        )

    if start_date and end_date and start_date > end_date:
        st.warning("시작 날짜가 종료 날짜보다 늦습니다.")

    b1, b2 = st.columns(2)
    with b1:
        reset_clicked = st.button("초기화", use_container_width=True, key="btn_filter_reset")
    with b2:
        confirm_clicked = st.button("결정", type="primary", use_container_width=True, key="btn_filter_confirm")
    if reset_clicked:
        handle_reset_filter()
    if confirm_clicked:
        handle_apply_filter(
            patient_name=patient_name,
            start_date=start_date,
            end_date=end_date,
            modality=modality,
            view_position=view_position,
            status=status,
        )


def _filter_chips(f: dict) -> str:
    chips = []
    if f.get("patient_name"):
        chips.append(f"이름: {f['patient_name']}")
    if f.get("start_date") or f.get("end_date"):
        chips.append(f"기간: {f.get('start_date') or ''} ~ {f.get('end_date') or ''}")
    if f.get("modality"):
        chips.append(f"모달리티: {f['modality']}")
    if f.get("view_position"):
        chips.append(f"방향: {f['view_position']}")
    if f.get("status"):
        chips.append(f"상태: {STATUS_LABELS.get(f['status'], f['status'])}")
    return "".join(f'<span class="chip">{c}</span>' for c in chips)


def render_dicom_list_ui() -> None:
    role_text = {"registrar": "내가 등록한 검사", "reviewer": "나에게 배정된 검사", "admin": "전체 검사"}
    role = (st.session_state.get("user") or {}).get("role")
    st.markdown('<div class="list-page-title">영상 리스트</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="page-subtitle">{role_text.get(role, "")}</div>', unsafe_allow_html=True)

    try:
        df = load_dicom_records(st.session_state.get("filter_conditions"))
    except Exception as e:
        st.error(f"목록을 불러오지 못했습니다: {e}")
        df = None
    if df is None:
        df = pd.DataFrame(columns=TABLE_COLUMNS + ["study_id"])

    left_col, right_col = st.columns([1.35, 1], gap="large")
    selected_row = None

    # 좌측: 필터 및 검색 버튼 + dicom 리스트 표 영역
    with left_col:
        with st.container(border=True):
            b1, b2 = st.columns([3, 1])
            with b1:
                if st.button("🔎 필터 및 검색", use_container_width=True, key="btn_open_filter_modal"):
                    _filter_modal_ui()
            with b2:
                if st.button("↻ 새로고침", use_container_width=True, key="btn_refresh"):
                    st.rerun()

            filters = st.session_state.get("filter_conditions") or {}
            chips = _filter_chips(filters)
            st.markdown(chips if chips else '<span class="chip">필터 없음</span>', unsafe_allow_html=True)
            st.markdown(f'<div class="box-heading">검사 목록 · {len(df)}건</div>', unsafe_allow_html=True)

            if not df.empty:
                event = st.dataframe(
                    df[TABLE_COLUMNS],
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="study_table",
                    height=min(36 * (len(df) + 1) + 3, 560),
                )
                rows = event.selection.rows if event and event.selection else []
                if rows and rows[0] < len(df):
                    selected_row = df.iloc[rows[0]].to_dict()
                st.caption("행을 클릭하면 오른쪽에 미리보기가 표시됩니다.")
            else:
                st.dataframe(pd.DataFrame(columns=TABLE_COLUMNS), use_container_width=True, hide_index=True)
                st.caption("표시할 검사가 없습니다.")

    # 우측: 상단 미리보기 영역 / 하단 정보 표시 영역
    with right_col:
        with st.container(border=True):
            st.markdown('<div class="box-heading">미리보기</div>', unsafe_allow_html=True)
            if selected_row is None:
                st.info("목록에서 검사를 선택하세요.")
            else:
                try:
                    image = load_preview_image(selected_row["study_id"])
                except Exception as e:
                    image = None
                    st.error(f"미리보기를 만들지 못했습니다: {e}")
                if image is not None:
                    st.image(image, use_container_width=True)
                else:
                    st.warning("이 PC에 DICOM 파일이 없습니다. (data/dicom 폴더 확인)")

        with st.container(border=True):
            st.markdown('<div class="box-heading">정보</div>', unsafe_allow_html=True)
            if selected_row is None:
                st.info("검사를 선택하면 환자 정보와 판독문이 표시됩니다.")
                return

            info = load_study_info(selected_row["study_id"]) or {}
            age = info.get("patient_age")
            status = info.get("status")
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f"**환자** {info.get('patient_name', '-')} ({info.get('patient_id', '-')})")
                st.markdown(f"**성별/나이** {info.get('patient_sex') or '-'} / {f'{age}세' if age is not None else '-'}")
                st.markdown(f"**검사일** {info.get('study_date', '-')}")
            with c2:
                st.markdown(f"**모달리티** {info.get('modality') or '-'} · {info.get('view_position') or '-'}")
                st.markdown(f"**등록** {info.get('registered_by', '-')} · **검토** {info.get('reviewer', '-')}")
                st.markdown(
                    f'**상태** <span class="status-badge status-{status}" style="margin-left:0">'
                    f"{STATUS_LABELS.get(status, status or '-')}</span>",
                    unsafe_allow_html=True,
                )

            st.markdown("**판독 소견**")
            if info.get("report"):
                st.info(info["report"])
            else:
                st.caption("아직 작성된 판독문이 없습니다.")

            if st.button("상세 보기 →", type="primary", use_container_width=True, key="btn_open_detail"):
                handle_open_detail(selected_row["study_id"])

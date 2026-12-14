from datetime import datetime

import pandas as pd
import streamlit as st

from firebase_db import get_db

ROLES = ("admin", "registrar", "reviewer")

# ==========================================
# 저장소 조회 함수 (구현 필요 / 현재 예시 데이터 반환)
# ==========================================

def fetch_users() -> list[dict]:
    """사용자 목록을 조회해 반환하는 저장소 함수입니다.

    [구현해야 할 내용]
    1. Firestore users 컬렉션(또는 사용자 저장소)에서 전체 사용자 문서 조회
    2. [{"uid": ..., "display_name": ..., "email": ..., "role": ...}, ...] 형태 반환
       (uid는 문서 ID)
    """
    # 1. users 컬렉션 전체 조회
    try:
        docs = get_db().collection("users").stream()
        users = [{"uid": d.id, **(d.to_dict() or {})} for d in docs]
    except Exception as e:
        st.error(f"사용자 목록을 불러오지 못했습니다: {e}")
        return []

    # 2. 화면에 필요한 필드만, 이름순으로 반환
    users = [
        {
            "uid": u["uid"],
            "display_name": u.get("display_name", ""),
            "email": u.get("email", ""),
            "role": u.get("role", ""),
        }
        for u in users
    ]
    return sorted(users, key=lambda u: (u["display_name"], u["email"]))


def fetch_studies() -> list[dict]:
    """검사 목록을 조회해 반환하는 저장소 함수입니다.

    [구현해야 할 내용]
    1. Firestore studies 컬렉션(또는 검사 저장소)에서 전체 검사 문서 조회
    2. registered_by, reviewer는 uid로 저장되어 있으므로
       화면에 보여줄 때는 fetch_users() 결과로 이름(display_name)으로 바꾸기
    3. [{"study_id": ..., "patient_name": ..., "patient_id": ..., "study_date": ...,
        "registered_by": ..., "reviewer": ..., "status": ...}, ...] 형태 반환
    """
    # 1. studies 컬렉션 전체 조회
    try:
        docs = list(get_db().collection("studies").stream())
    except Exception as e:
        st.error(f"검사 목록을 불러오지 못했습니다: {e}")
        return []

    # 2. uid → 이름 변환표 (탈퇴 등으로 없는 사용자는 "(알 수 없음)")
    names = {u["uid"]: u["display_name"] or u["email"] for u in fetch_users()}

    def _name(uid: str | None) -> str:
        if not uid:
            return "-"
        return names.get(uid, "(알 수 없음)")

    # 검사일: Firestore Timestamp → "YYYY-MM-DD" (화면에서 문자열로 정렬/표시함)
    def _date(value) -> str:
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d")
        return str(value) if value else "-"

    # 3. 화면용 형태로 반환
    return [
        {
            "study_id": d.id,
            "patient_name": s.get("patient_name", ""),
            "patient_id": s.get("patient_id", ""),
            "study_date": _date(s.get("study_date")),
            "registered_by": _name(s.get("registered_by")),
            "reviewer": _name(s.get("reviewer")),
            "status": s.get("status", ""),
        }
        for d in docs
        for s in [d.to_dict() or {}]
    ]


# ==========================================
# 동작 함수 (구현 필요)
# ==========================================

def handle_update_role(uid: str, role: str) -> None:
    """사용자 역할 '변경 저장' 버튼 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. 자기 자신의 관리자 권한 해제 방지 검증
       (uid == st.session_state["user"]["uid"] 이고 role != "admin" 이면 st.error 후 종료)
    2. Firestore users/{uid} 문서의 role 업데이트
    3. 사용자 이름 캐시가 있다면 초기화, st.toast("역할을 변경했습니다.") 후 st.rerun() 호출
    """
    me = st.session_state.get("user") or {}
    if me.get("role") != "admin":  # 화면과 별개로 데이터 변경 경로에서도 권한 확인
        st.error("관리자만 변경할 수 있습니다.")
        return

    # 1. 자기 자신의 관리자 권한 해제 방지
    #    (관리자만 이 화면을 쓰므로, 이 검사만으로 관리자가 0명이 되는 일도 막힘)
    if uid == me.get("uid") and role != "admin":
        st.error("자기 자신의 관리자 권한은 해제할 수 없습니다.")
        return
    if role not in ROLES:
        st.error(f"알 수 없는 역할입니다: {role}")
        return

    # 2. users/{uid} 문서의 role 업데이트
    try:
        get_db().collection("users").document(uid).update({"role": role})
    except Exception as e:
        st.error(f"역할을 변경하지 못했습니다: {e}")
        return

    # 3. (이름 캐시는 사용하지 않음) 완료 메시지
    #    버튼의 on_click 콜백으로 실행되므로 st.rerun() 없이도 끝나면 화면이 다시 그려짐
    #    (콜백 안에서 st.rerun() 은 동작하지 않음)
    st.toast("역할을 변경했습니다.")


def handle_change_reviewer(study_id: str, reviewer_uid: str) -> None:
    """검토 담당자 '배정 변경' 버튼 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. Firestore studies/{study_id} 문서의 reviewer를 reviewer_uid로 갱신
    2. st.toast("검토 담당자를 변경했습니다.") 후 st.rerun() 호출
    """
    if (st.session_state.get("user") or {}).get("role") != "admin":  # 데이터 변경 경로 권한 확인
        st.error("관리자만 변경할 수 있습니다.")
        return
    if not study_id or not reviewer_uid:
        st.error("검사와 검토 담당자를 선택해 주세요.")
        return

    try:
        db = get_db()
        # 목록을 불러온 뒤 역할이 바뀌었을 수 있으므로 실제 검토 담당자인지 다시 확인
        reviewer = db.collection("users").document(reviewer_uid).get()
        if not reviewer.exists or (reviewer.to_dict() or {}).get("role") != "reviewer":
            st.error("선택한 사용자는 검토 담당자가 아닙니다. 화면을 새로고침해 주세요.")
            return

        # 1. studies/{study_id} 문서의 reviewer 갱신
        db.collection("studies").document(study_id).update({"reviewer": reviewer_uid})
    except Exception as e:
        st.error(f"검토 담당자를 변경하지 못했습니다: {e}")
        return

    # 2. 완료 메시지
    #    버튼의 on_click 콜백으로 실행되므로 st.rerun() 없이도 끝나면 화면이 다시 그려짐
    st.toast("검토 담당자를 변경했습니다.")

# ==========================================
# UI 외형 렌더링
# ==========================================

def render_admin_ui() -> None:
    st.markdown('<div class="list-page-title">관리</div>', unsafe_allow_html=True)
    st.markdown('<div class="page-subtitle">사용자 역할과 검사의 검토 담당자를 관리합니다</div>',
                unsafe_allow_html=True)
    tab_users, tab_assign = st.tabs(["사용자 역할", "검토 담당자 배정"])

    users = fetch_users() or []
    role_labels = {
        "admin": "관리 담당자",
        "registrar": "등록 담당자",
        "reviewer": "검토 담당자",
    }

    # 1. 사용자 역할 탭
    with tab_users:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "이름": u.get("display_name"),
                        "이메일": u.get("email"),
                        "역할": role_labels.get(u.get("role"), u.get("role")),
                    }
                    for u in users
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )

        if users:
            with st.container(border=True):
                user_display_map = {
                    u["uid"]: f"{u.get('display_name')} ({u.get('email')})"
                    for u in users
                }
                uid = st.selectbox(
                    "변경할 사용자",
                    options=list(user_display_map.keys()),
                    format_func=lambda x: user_display_map[x],
                    key="admin_select_user",
                )
                current_role = next((u.get("role") for u in users if u["uid"] == uid), "reviewer")
                role_keys = list(role_labels.keys())
                role = st.selectbox(
                    "역할",
                    options=role_keys,
                    index=role_keys.index(current_role) if current_role in role_keys else 0,
                    format_func=lambda r: role_labels.get(r, r),
                    key=f"role_{uid}",
                )
                # on_click 콜백: 화면에 보이던 시점의 uid/role 이 그대로 전달됨
                # (클릭 후 다시 실행되며 목록이 바뀌어도 다른 사용자로 바뀌지 않음)
                st.button(
                    "변경 저장", type="primary", key="btn_update_role",
                    on_click=handle_update_role, kwargs={"uid": uid, "role": role},
                )

    # 2. 검토 담당자 배정 탭
    with tab_assign:
        studies = fetch_studies() or []
        status_labels = {
            "registered": "판독 대기",
            "in_review": "판독 중",
            "reviewed": "판독 완료",
        }
        reviewers = [u for u in users if u.get("role") == "reviewer"]

        if not studies:
            st.caption("등록된 검사가 없습니다.")
            return
        if not reviewers:
            st.caption("검토 담당자 계정이 없습니다. 먼저 사용자 역할을 지정하세요.")
            return

        studies.sort(key=lambda s: s.get("study_date", ""), reverse=True)
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "환자 이름": s.get("patient_name"),
                        "환자id": s.get("patient_id"),
                        "검사일": s.get("study_date"),
                        "등록자": s.get("registered_by"),
                        "검토자": s.get("reviewer"),
                        "상태": status_labels.get(s.get("status"), s.get("status")),
                    }
                    for s in studies
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )

        with st.container(border=True):
            study_display_map = {
                s["study_id"]: f"{s.get('patient_name')} · {s.get('study_date')} · {s.get('patient_id')}"
                for s in studies
            }
            sid = st.selectbox(
                "검사 선택",
                options=list(study_display_map.keys()),
                format_func=lambda x: study_display_map[x],
                key="admin_select_study",
            )
            reviewer_display_map = {
                r["uid"]: f"{r.get('display_name')} ({r.get('email')})"
                for r in reviewers
            }
            rid = st.selectbox(
                "새 검토 담당자",
                options=list(reviewer_display_map.keys()),
                format_func=lambda x: reviewer_display_map[x],
                key="admin_select_reviewer",
            )
            # on_click 콜백: 화면에 보이던 시점의 검사/검토자가 그대로 전달됨
            # (클릭 후 다시 실행되며 검토자 목록이 바뀌어도 다른 검토자에게 배정되지 않음)
            st.button(
                "배정 변경", type="primary", key="btn_change_reviewer",
                on_click=handle_change_reviewer, kwargs={"study_id": sid, "reviewer_uid": rid},
            )
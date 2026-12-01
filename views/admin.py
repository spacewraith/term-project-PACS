import pandas as pd
import streamlit as st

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
    # TODO: 실제 저장소 조회 코드로 교체
    return [
        {"uid": "u_admin_1", "display_name": "김관리", "email": "admin@pacs.local", "role": "admin"},
        {"uid": "u_reg_1", "display_name": "이등록", "email": "reg@pacs.local", "role": "registrar"},
        {"uid": "u_rev_1", "display_name": "박판독", "email": "rev1@pacs.local", "role": "reviewer"},
        {"uid": "u_rev_2", "display_name": "최검토", "email": "rev2@pacs.local", "role": "reviewer"},
    ]


def fetch_studies() -> list[dict]:
    """검사 목록을 조회해 반환하는 저장소 함수입니다.

    [구현해야 할 내용]
    1. Firestore studies 컬렉션(또는 검사 저장소)에서 전체 검사 문서 조회
    2. registered_by, reviewer는 uid로 저장되어 있으므로
       화면에 보여줄 때는 fetch_users() 결과로 이름(display_name)으로 바꾸기
    3. [{"study_id": ..., "patient_name": ..., "patient_id": ..., "study_date": ...,
        "registered_by": ..., "reviewer": ..., "status": ...}, ...] 형태 반환
    """
    # TODO: 실제 저장소 조회 코드로 교체
    return [
        {
            "study_id": "STD-101",
            "patient_name": "남재희",
            "patient_id": "PT-0001",
            "study_date": "2026-11-28",
            "registered_by": "이등록",
            "reviewer": "박판독",
            "status": "registered",
        },
        {
            "study_id": "STD-102",
            "patient_name": "한지민",
            "patient_id": "PT-0002",
            "study_date": "2026-11-29",
            "registered_by": "이등록",
            "reviewer": "최검토",
            "status": "reviewed",
        },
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
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write(f"역할 변경 요청: uid={uid}, role={role}")


def handle_change_reviewer(study_id: str, reviewer_uid: str) -> None:
    """검토 담당자 '배정 변경' 버튼 클릭 시 호출되는 함수입니다.

    [구현해야 할 내용]
    1. Firestore studies/{study_id} 문서의 reviewer를 reviewer_uid로 갱신
    2. st.toast("검토 담당자를 변경했습니다.") 후 st.rerun() 호출
    """
    # TODO: 위 내용을 구현한 뒤 아래 줄을 지우세요.
    st.write(f"검토 담당자 변경 요청: study_id={study_id}, reviewer_uid={reviewer_uid}")

# ==========================================
# UI 외형 렌더링
# ==========================================

def render_admin_ui() -> None:
    st.markdown('<div class="list-page-title">관리</div>', unsafe_allow_html=True)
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
                if st.button("변경 저장", type="primary", key="btn_update_role"):
                    handle_update_role(uid=uid, role=role)

    # 2. 검토 담당자 배정 탭
    with tab_assign:
        studies = fetch_studies() or []
        status_labels = {
            "registered": "등록됨",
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
            if st.button("배정 변경", type="primary", key="btn_change_reviewer"):
                handle_change_reviewer(study_id=sid, reviewer_uid=rid)
import pandas as pd
import streamlit as st

# ==========================================
# UI 외형 렌더링
# ==========================================

def render_admin_ui() -> None:
    st.markdown('<div class="list-page-title">관리</div>', unsafe_allow_html=True)
    tab_users, tab_assign = st.tabs(["사용자 역할", "검토 담당자 배정"])

    # users = fetch_users() or []
    users = []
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
                    # handle_update_role(uid=uid, role=role)
                    st.write(f"역할 변경 요청: uid={uid}, role={role}")

    # 2. 검토 담당자 배정 탭
    with tab_assign:
        # studies = fetch_studies() or []
        studies = []
        status_labels = {
            "registered": "등록됨",
            "reviewed": "검토 완료",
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
                # handle_change_reviewer(study_id=sid, reviewer_uid=rid)
                st.write(f"검토 담당자 변경 요청: study_id={sid}, reviewer_uid={rid}")
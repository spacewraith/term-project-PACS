"""Firebase 연결 확인용 스크립트 (프로젝트 폴더에서 실행)

    python check_db.py
"""

from datetime import datetime

from firebase_db import get_db

TEST_COLLECTION = "_connection_test"   # 테스트용 컬렉션 (마지막에 지움)


def main():
    # 1. 연결
    print("1. Firebase 연결 중...")
    try:
        db = get_db()
    except FileNotFoundError as e:
        print(f"   ✗ 키 파일을 찾을 수 없습니다: {e}")
        print("     → serviceAccountKey.json이 app.py와 같은 폴더에 있는지 확인하세요.")
        return
    except Exception as e:
        print(f"   ✗ 연결 실패: {e}")
        return
    print(f"   ✓ 연결 성공 (프로젝트: {db.project})")

    # 2. 쓰기
    print("2. 테스트 문서 쓰기...")
    try:
        _, ref = db.collection(TEST_COLLECTION).add({"message": "hello", "at": datetime.now()})
    except Exception as e:
        print(f"   ✗ 쓰기 실패: {e}")
        if "does not exist" in str(e) or "NotFound" in type(e).__name__:
            print("     → Firebase 콘솔에서 Firestore Database를 아직 만들지 않은 것 같습니다.")
        return
    print(f"   ✓ 쓰기 성공 (문서 ID: {ref.id})")

    # 3. 읽기
    print("3. 방금 쓴 문서 읽기...")
    snap = ref.get()
    if snap.exists and snap.to_dict().get("message") == "hello":
        print(f"   ✓ 읽기 성공: {snap.to_dict()}")
    else:
        print("   ✗ 읽기 실패: 문서를 찾지 못했습니다.")
        return

    # 4. 삭제
    print("4. 테스트 문서 삭제...")
    ref.delete()
    print(f"   ✓ 삭제 성공 (남은 문서: {not ref.get().exists and '없음'})")

    # 5. 현재 저장된 데이터 개수
    print("5. 현재 데이터 개수")
    for name in ["users", "studies"]:
        count = sum(1 for _ in db.collection(name).stream())
        print(f"   - {name}: {count}개")

    print("\n✅ Firebase 연결이 정상입니다.")


if __name__ == "__main__":
    main()
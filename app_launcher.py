# app_launcher.py — MoneyChung Global Scanner 실행기 (Streamlit 대시보드 런처)

import sys
import subprocess
from pathlib import Path
import webbrowser
import time


def get_base_dir() -> Path:
    """
    PyInstaller로 묶인 EXE / 그냥 .py 실행 둘 다 대응해서
    '프로젝트 기준 폴더'를 찾아준다.

    우선순위:
    1) frozen(EXE)이면 sys.argv[0] 기준 폴더
    2) 그 폴더에 dashboard.py 없으면, 한 단계 위 폴더도 체크
    3) .py 실행이면 __file__ 기준 폴더
    """
    if getattr(sys, "frozen", False):
        # EXE로 실행되는 경우: EXE가 놓인 위치 기준
        exe_dir = Path(sys.argv[0]).resolve().parent
        base_dir = exe_dir

        dash_here = base_dir / "dashboard.py"
        if dash_here.exists():
            return base_dir

        # dist 폴더에서 실행하는 경우 → 상위 폴더에 프로젝트가 있을 가능성 높음
        parent = base_dir.parent
        dash_parent = parent / "dashboard.py"
        if dash_parent.exists():
            return parent

        # 마지막 fallback
        return exe_dir
    else:
        # .py로 직접 실행하는 경우
        return Path(__file__).resolve().parent


def main():
    base_dir = get_base_dir()
    print(f"[LAUNCHER] base_dir = {base_dir}")

    dashboard = base_dir / "dashboard.py"
    if not dashboard.exists():
        print("[ERROR] dashboard.py 파일을 찾을 수 없습니다.")
        print("        app_launcher.exe / app_launcher.py와 같은 폴더 또는 바로 윗폴더에")
        print("        dashboard.py가 있어야 합니다.")
        print(f"        현재 기준 폴더: {base_dir}")
        try:
            input("엔터를 누르면 종료합니다...")
        except Exception:
            pass
        return

    data_dir = base_dir / "data"
    if not data_dir.exists():
        print("[WARN] data 폴더가 없습니다. 최초 실행이면 이후에 코드에서 생성될 수 있습니다.")

    # 사용할 포트
    port = 8502

    # 어떤 파이썬으로 streamlit을 띄울지 결정
    # - EXE(frozen)인 경우: 시스템에 설치된 python 명령 사용 (python -m streamlit ...)
    # - .py 실행인 경우: 현재 인터프리터(sys.executable) 사용
    if getattr(sys, "frozen", False):
        py_cmd = "python"  # 필요하면 "py"로 바꿔도 됨
    else:
        py_cmd = sys.executable

    print(f"[LAUNCHER] 사용하는 Python 명령 = {py_cmd}")

    # 실행할 명령: python -m streamlit run dashboard.py --server.port=8502
    cmd = [
        py_cmd,
        "-m",
        "streamlit",
        "run",
        "dashboard.py",
        "--server.port",
        str(port),
        "--server.headless",
        "false",
    ]

    print("[LAUNCHER] Streamlit 대시보드를 실행합니다...")
    print("           명령어:", " ".join(cmd))
    print("           이 창을 닫으면 대시보드도 함께 종료됩니다.")

    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(base_dir),  # 반드시 프로젝트 폴더 기준으로 실행
        )
    except Exception as e:
        print(f"[ERROR] Streamlit 실행 중 오류: {e}")
        print("        'pip install streamlit' 또는 파이썬 설치/환경변수를 확인하세요.")
        try:
            input("엔터를 누르면 종료합니다...")
        except Exception:
            pass
        return

    # 브라우저 자동 열기 (약간의 딜레이 후)
    time.sleep(3)
    url = f"http://localhost:{port}"
    print(f"[LAUNCHER] 브라우저에서 접속: {url}")
    try:
        webbrowser.open(url)
    except Exception:
        print("[WARN] 브라우저 자동 실행 실패. 직접 URL을 입력하세요:", url)

    # 자식 프로세스(스트림릿)가 끝날 때까지 대기
    try:
        proc.wait()
    except KeyboardInterrupt:
        print("\n[LAUNCHER] 강제 종료 요청. Streamlit 프로세스를 종료합니다.")
        proc.terminate()

    print("[LAUNCHER] 종료합니다.")
    try:
        input("엔터를 누르면 창이 닫힙니다...")
    except Exception:
        pass


if __name__ == "__main__":
    main()

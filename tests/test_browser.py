"""브라우저 점검: 그림 첨부 흐름과 오류 경로. Edge·Node가 있을 때만 실행한다.
페이지의 fetch를 가로채므로 Gemini를 부르지 않는다."""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EDGE = next((p for p in [
    os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
    os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
] if os.path.exists(p)), None)
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(not (EDGE and NODE), reason="Edge 또는 Node가 없음")


@pytest.fixture(scope="module")
def base_url():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--port", str(port)], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
            break
        except OSError:
            time.sleep(0.25)
    yield f"http://127.0.0.1:{port}/"
    server.kill()


def run_check(script: str, base_url: str, tmp_path) -> None:
    out = subprocess.run([NODE, str(ROOT / "tests/browser" / script), base_url, EDGE, str(tmp_path / "edge")],
                         capture_output=True, text=True, encoding="utf-8", timeout=120)
    results = json.loads(out.stdout.strip().splitlines()[-1])
    failed = [r for r in results if not r["ok"]]
    assert results and not failed, failed


def test_image_attach_flow(base_url, tmp_path):
    run_check("attach_check.mjs", base_url, tmp_path)


def test_error_paths_in_browser(base_url, tmp_path):
    run_check("error_check.mjs", base_url, tmp_path)

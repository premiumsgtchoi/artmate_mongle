"""브라우저 점검(그림 첨부 흐름): 대화 첫 메시지에 그림, 첨부 직후 바로 전송, 새 대화로 준비 취소.
Edge·Node가 있을 때만 실행한다. 페이지의 fetch를 가로채므로 Gemini를 부르지 않는다."""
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


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_image_attach_flow(tmp_path):
    port = free_port()
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--port", str(port)], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
                break
            except OSError:
                time.sleep(0.25)
        out = subprocess.run([NODE, str(ROOT / "tests/browser/attach_check.mjs"), f"http://127.0.0.1:{port}/",
                              EDGE, str(tmp_path / "edge")], capture_output=True, text=True, encoding="utf-8", timeout=120)
        results = json.loads(out.stdout.strip().splitlines()[-1])
    finally:
        server.kill()
    failed = [r for r in results if not r["ok"]]
    assert results and not failed, failed

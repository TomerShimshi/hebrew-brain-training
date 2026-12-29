"""The Cloud Run wrapper: pauses idle pages, compresses, changes nothing else."""

import importlib.util
from pathlib import Path

import pytest
from starlette.testclient import TestClient

MODULE = Path(__file__).resolve().parent.parent / "gcp" / "cloud_run_app.py"


@pytest.fixture(scope="module")
def client():
    spec = importlib.util.spec_from_file_location("cloud_run_app", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return TestClient(module.app)


@pytest.mark.parametrize("path", ["/", "/simon"])
def test_app_page_gets_the_idle_script(client, path):
    page = client.get(path).text
    assert page.count("const IDLE_MS = 420000;") == 1  # 7 minutes
    assert page.index("IDLE_MS") < page.index("python.js")  # before Flet's scripts
    assert "flutter_bootstrap.js" in page and page.rstrip().endswith("</html>")


def test_big_files_are_compressed(client):
    response = client.get("/main.dart.wasm")
    assert response.headers["content-encoding"] == "gzip"
    assert response.headers["content-type"] == "application/wasm"
    assert response.content[:4] == b"\0asm"


def test_websocket_still_connects(client):
    with client.websocket_connect("/ws"):
        pass

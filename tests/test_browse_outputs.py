"""Small read-only gallery checks; no Docker daemon is required."""

from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from tools.browse_outputs import make_handler, safe_path


def test_safe_path_blocks_traversal_and_outside_symlink(tmp_path: Path) -> None:
    root = tmp_path / "outputs"
    root.mkdir()
    assert safe_path(root, "plots/figure.png") == root / "plots" / "figure.png"
    with pytest.raises(PermissionError):
        safe_path(root, "../elsewhere")
    (root / "outside").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(PermissionError):
        safe_path(root, "outside/secret.png")


def test_gallery_filters_and_serves_only_plots(tmp_path: Path) -> None:
    root = tmp_path / "outputs"
    plots = root / "case" / "diagnostics"
    plots.mkdir(parents=True)
    (plots / "zwt.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (plots / "npp.pdf").write_bytes(b"%PDF-1.4\n")
    (plots / "secret.txt").write_text("not served")
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(root))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with urlopen(base + "/?path=case/diagnostics") as response:
            html = response.read().decode()
        assert "zwt.png" in html and "npp.pdf" in html
        assert "secret.txt" not in html
        with urlopen(base + "/?path=case/diagnostics&q=zwt") as response:
            filtered = response.read().decode()
        assert "zwt.png" in filtered and "npp.pdf" not in filtered
        with urlopen(base + "/file/case/diagnostics/zwt.png") as response:
            assert response.headers["Content-Type"] == "image/png"
            assert response.read().startswith(b"\x89PNG")
        with pytest.raises(HTTPError) as error:
            urlopen(base + "/file/case/diagnostics/secret.txt")
        assert error.value.code == 404
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

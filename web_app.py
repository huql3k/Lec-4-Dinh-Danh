"""
Lightweight local web server & JSON REST API for the Lab 04: Naming Frontend UI.
Uses only Python's standard library (http.server) to keep the standalone EXE tiny (~4.5 MB)
while delivering a modern, responsive HTML/CSS/SVG interactive frontend.
"""

import json
import os
import socket
import socketserver
import subprocess
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse

from models import LookupResult
from network_system import ConnectedCarSystem
from simulation import run_requirement_3_experiment


def _frontend_dir() -> Path:
    """Resolve frontend asset directory for both source runs and PyInstaller onefile EXE."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "frontend"
    return Path(__file__).resolve().parent / "frontend"


def _serialize_lookup(r: LookupResult) -> Dict[str, object]:
    return {
        "method": r.method,
        "car_id": r.car_id,
        "start_node": r.start_node,
        "found": r.found,
        "access_address": r.access_address,
        "found_at_node": r.found_at_node,
        "contacted_sequence": r.contacted_sequence,
        "total_nodes_contacted": r.total_nodes_contacted,
        "network_nodes_contacted": r.network_nodes_contacted,
        "directory_nodes_contacted": r.directory_nodes_contacted,
        "hops": r.hops,
        "steps": r.steps,
        "metadata": r.metadata,
    }


class AppState:
    """Thread-safe container holding the active ConnectedCarSystem and UI history."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.system = ConnectedCarSystem()
        self.total_migrations = 0
        self.activity_log: List[Dict[str, object]] = []
        self.last_comparison: Optional[Dict[str, object]] = None
        self.req3_report: Optional[Dict[str, object]] = None
        self._push_log("init", "Khởi tạo hệ thống gồm 4 nút mạng (3, 9, 17, 25) và 5 ô tô kết nối.")

    def _push_log(self, kind: str, message: str, detail: Optional[Dict[str, object]] = None) -> None:
        entry: Dict[str, object] = {
            "id": len(self.activity_log) + 1,
            "time": time.strftime("%H:%M:%S"),
            "kind": kind,
            "message": message,
        }
        if detail:
            entry["detail"] = detail
        self.activity_log.insert(0, entry)
        if len(self.activity_log) > 30:
            self.activity_log.pop()

    def build_state_payload(self) -> Dict[str, object]:
        snap = self.system.get_system_snapshot()
        dir_tree = {
            did: {
                "dir_id": d.dir_id,
                "level": d.level,
                "parent_id": d.parent_id,
                "children_ids": list(d.children_ids),
                "network_node_id": d.network_node_id,
                "records": dict(d.records),
            }
            for did, d in self.system.directory_tree.items()
        }
        return {
            "sorted_node_ids": list(self.system.sorted_node_ids),
            "chord_bits": self.system.CHORD_BITS,
            "chord_ring_size": self.system.CHORD_RING_SIZE,
            "multicast_groups": {k: list(v) for k, v in self.system.multicast_groups.items()},
            "nodes": snap["nodes"],
            "cars": snap["cars"],
            "directory_tree": dir_tree,
            "total_migrations": self.total_migrations,
            "activity_log": list(self.activity_log),
            "last_comparison": self.last_comparison,
            "req3_report": self.req3_report,
        }

    def reset(self) -> Dict[str, object]:
        with self.lock:
            self.system = ConnectedCarSystem()
            self.total_migrations = 0
            self.activity_log.clear()
            self.last_comparison = None
            self.req3_report = None
            self._push_log("init", "Đã đặt lại hệ thống về trạng thái ban đầu (4 nút, 5 ô tô).")
            return self.build_state_payload()

    def add_car(self, car_id: str, model: str, plate: str, node_id: int) -> Tuple[Dict[str, object], Dict[str, object]]:
        with self.lock:
            car = self.system.add_car(car_id.strip().upper(), model.strip(), plate.strip(), int(node_id))
            self._push_log(
                "add",
                f"Thêm {car.car_id} ({car.model}) tại Nút {car.current_node_id} — {car.access_address}.",
            )
            return (
                {
                    "car_id": car.car_id,
                    "current_node_id": car.current_node_id,
                    "access_address": car.access_address,
                },
                self.build_state_payload(),
            )

    def remove_car(self, car_id: str) -> Dict[str, object]:
        with self.lock:
            cid = car_id.strip().upper()
            self.system.remove_car(cid)
            self._push_log("delete", f"Đã xóa ô tô {cid} khỏi toàn bộ dịch vụ định vị.")
            return self.build_state_payload()

    def move_car(self, car_id: str, target_node_id: int) -> Tuple[Dict[str, object], Dict[str, object]]:
        with self.lock:
            cid = car_id.strip().upper()
            info = self.system.move_car(cid, int(target_node_id))
            self.total_migrations += 1
            self._push_log(
                "move",
                f"{cid}: Nút {info['from_node']} → Nút {info['to_node']} ({info['new_address']}), LCA={info['hierarchy_lca']}.",
                detail=info,
            )
            return info, self.build_state_payload()

    def lookup(
        self,
        method: str,
        car_id: str,
        start_node_id: int,
        multicast_group: Optional[str] = None,
    ) -> Dict[str, object]:
        with self.lock:
            cid = car_id.strip().upper()
            start = int(start_node_id)
            m = method.strip().lower()
            if m == "broadcast":
                res = self.system.lookup_broadcast(cid, start)
            elif m == "multicast":
                grp = multicast_group.strip().upper() if multicast_group else None
                res = self.system.lookup_multicast(cid, start, grp or None)
            elif m in ("forwarding", "forwarding_pointers"):
                res = self.system.lookup_forwarding_pointers(cid, start)
            elif m in ("home", "home_based"):
                res = self.system.lookup_home_based(cid, start)
            elif m in ("chord", "dht_chord"):
                res = self.system.lookup_chord(cid, start)
            elif m == "hierarchical":
                res = self.system.lookup_hierarchical(cid, start)
            else:
                raise ValueError(f"Phương pháp không hợp lệ: '{method}'.")

            payload = _serialize_lookup(res)
            self._push_log(
                "lookup",
                f"[{res.method}] Tìm {cid} từ Nút {start}: "
                f"{'Tìm thấy tại Nút ' + str(res.found_at_node) if res.found else 'Không thấy'} "
                f"({res.total_nodes_contacted} nút liên hệ).",
            )
            return {"result": payload, "state": self.build_state_payload()}

    def compare_all(self, car_id: str, start_node_id: int) -> Dict[str, object]:
        with self.lock:
            cid = car_id.strip().upper()
            start = int(start_node_id)
            fp_start = self.system.cars[cid].home_node_id if cid in self.system.cars else start
            results = self.system.compare_all_methods(cid, start_node_id=start, fp_start_node_id=fp_start)
            serialized = [_serialize_lookup(r) for r in results]
            self.last_comparison = {
                "car_id": cid,
                "start_node": start,
                "fp_start_node": fp_start,
                "results": serialized,
            }
            best = min((r for r in results if r.found), key=lambda x: x.total_nodes_contacted, default=None)
            best_txt = f"Tối ưu nhất: {best.method} ({best.total_nodes_contacted} nút)" if best else ""
            self._push_log("compare", f"So sánh 5 phương pháp tìm {cid} từ Nút {start}. {best_txt}")
            return {"comparison": self.last_comparison, "state": self.build_state_payload()}

    def run_req3(self) -> Dict[str, object]:
        with self.lock:
            # Reset live system and replay the exact Requirement 3 route so the live topology matches!
            self.system = ConnectedCarSystem()
            self.total_migrations = 0
            self.activity_log.clear()
            for target in (9, 17, 25):
                info = self.system.move_car("CAR-01", target)
                self.total_migrations += 1
                self._push_log(
                    "move",
                    f"[YC3] CAR-01: Nút {info['from_node']} → Nút {info['to_node']} ({info['new_address']}), LCA={info['hierarchy_lca']}.",
                    detail=info,
                )

            report = run_requirement_3_experiment(verbose=False)
            self.req3_report = report
            self.last_comparison = {
                "car_id": "CAR-01",
                "start_node": 3,
                "fp_start_node": 3,
                "results": report["scenarios"]["from_node_3"],
            }
            self._push_log(
                "req3",
                "Hoàn tất kịch bản Yêu cầu 3: CAR-01 di chuyển 3 → 9 → 17 → 25 và so sánh cả 5 phương pháp qua 3 điểm truy vấn.",
            )
            return {"report": report, "state": self.build_state_payload()}


STATIC_MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
    ".ico": "image/x-icon",
}


def _make_handler(app_state: AppState, static_root: Path):
    class NamingRequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args) -> None:
            # Keep console quiet during normal GUI usage
            return

        def _send_json(self, data: object, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(self, content: bytes, content_type: str, status: int = HTTPStatus.OK) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(content)

        def _read_json_body(self) -> Dict[str, object]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/api/state":
                with app_state.lock:
                    self._send_json(app_state.build_state_payload())
                return

            if path == "/api/health":
                self._send_json({"ok": True})
                return

            # Static frontend files
            rel = "index.html" if path in ("/", "") else path.lstrip("/")
            candidate = (static_root / rel).resolve()
            if not str(candidate).startswith(str(static_root.resolve())) or not candidate.is_file():
                self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
                return

            mime = STATIC_MIME.get(candidate.suffix.lower(), "application/octet-stream")
            self._send_bytes(candidate.read_bytes(), mime)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            try:
                body = self._read_json_body()

                if path == "/api/cars":
                    car_id = str(body.get("car_id", ""))
                    model = str(body.get("model", ""))
                    plate = str(body.get("license_plate", ""))
                    node_id = int(body.get("initial_node_id", 3))
                    if not car_id.strip() or not model.strip() or not plate.strip():
                        raise ValueError("Vui lòng nhập đầy đủ Định danh xe, Dòng xe và Biển số.")
                    car_info, state = app_state.add_car(car_id, model, plate, node_id)
                    self._send_json({"car": car_info, "state": state}, status=HTTPStatus.CREATED)
                    return

                if path.startswith("/api/cars/") and path.endswith("/move"):
                    car_id = unquote(path[len("/api/cars/") : -len("/move")])
                    target_node_id = int(body.get("target_node_id", 0))
                    info, state = app_state.move_car(car_id, target_node_id)
                    self._send_json({"migration": info, "state": state})
                    return

                if path == "/api/lookup":
                    res = app_state.lookup(
                        method=str(body.get("method", "")),
                        car_id=str(body.get("car_id", "")),
                        start_node_id=int(body.get("start_node_id", 3)),
                        multicast_group=body.get("multicast_group"),
                    )
                    self._send_json(res)
                    return

                if path == "/api/compare":
                    res = app_state.compare_all(
                        car_id=str(body.get("car_id", "")),
                        start_node_id=int(body.get("start_node_id", 3)),
                    )
                    self._send_json(res)
                    return

                if path == "/api/simulate-req3":
                    res = app_state.run_req3()
                    self._send_json(res)
                    return

                if path == "/api/reset":
                    state = app_state.reset()
                    self._send_json({"state": state})
                    return

                self._send_json({"error": "Endpoint not found"}, status=HTTPStatus.NOT_FOUND)
            except (ValueError, KeyError, TypeError) as err:
                self._send_json({"error": str(err)}, status=HTTPStatus.BAD_REQUEST)
            except Exception as err:
                self._send_json({"error": f"Lỗi máy chủ: {err}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_DELETE(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                if path.startswith("/api/cars/"):
                    car_id = unquote(path[len("/api/cars/") :])
                    state = app_state.remove_car(car_id)
                    self._send_json({"state": state})
                    return
                self._send_json({"error": "Endpoint not found"}, status=HTTPStatus.NOT_FOUND)
            except ValueError as err:
                self._send_json({"error": str(err)}, status=HTTPStatus.BAD_REQUEST)

    return NamingRequestHandler


def _find_chromium_browser() -> Optional[str]:
    """Find Edge or Chrome executable on Windows to open in clean standalone --app mode."""
    if os.name != "nt":
        return None
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        / "Microsoft"
        / "Edge"
        / "Application"
        / "msedge.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        / "Microsoft"
        / "Edge"
        / "Application"
        / "msedge.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        / "Google"
        / "Chrome"
        / "Application"
        / "chrome.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        / "Google"
        / "Chrome"
        / "Application"
        / "chrome.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return None


def _open_frontend_window(url: str) -> None:
    """Open the frontend as a clean app-style window (Edge/Chrome --app) or default browser."""
    browser = _find_chromium_browser()
    if browser:
        try:
            subprocess.Popen(
                [browser, f"--app={url}", "--window-size=1360,860"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except Exception:
            pass
    if os.name == "nt":
        try:
            os.startfile(url)  # type: ignore[attr-defined]
            return
        except Exception:
            pass


def _pick_port(preferred: int = 8765) -> int:
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    return 0


class FastLocalHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer that skips slow socket.getfqdn() (and idna/unicodedata) on localhost."""

    def server_bind(self) -> None:
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name = host or "127.0.0.1"
        self.server_port = port


def launch_web_app(port: int = 8765, open_browser: bool = True) -> None:
    """Start the local HTTP server and open the interactive frontend UI."""
    static_root = _frontend_dir()
    if not (static_root / "index.html").is_file():
        raise FileNotFoundError(f"Không tìm thấy thư mục giao diện frontend tại: {static_root}")

    chosen_port = _pick_port(port)
    app_state = AppState()
    handler_cls = _make_handler(app_state, static_root)
    server = FastLocalHTTPServer(("127.0.0.1", chosen_port), handler_cls)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"

    print("=" * 72)
    print("  LAB 04: ĐỊNH DANH (NAMING) — GIAO DIỆN MÔ PHỎNG Ô TÔ KẾT NỐI MẠNG")
    print("=" * 72)
    print(f"  Địa chỉ giao diện : {url}")
    print("  Trạng thái        : Đang chạy (nhấn Ctrl+C hoặc đóng cửa sổ này để tắt)")
    print("=" * 72)

    if open_browser:
        threading.Timer(0.35, _open_frontend_window, args=(url,)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nĐã dừng máy chủ giao diện.")
    finally:
        server.server_close()


if __name__ == "__main__":
    launch_web_app()

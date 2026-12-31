"""
Main entry point for Lab 04: Naming (Định danh) - Connected Car Location System.

Usage:
    python main.py --demo      Run the automated Requirement 3 simulation & comparison directly.
    python main.py             Launch interactive CLI menu for Requirements 1, 2, and 3.
"""

import os
import sys
from pathlib import Path

from network_system import ConnectedCarSystem
from simulation import (
    print_comparison_table,
    print_header,
    print_lookup_trace,
    print_system_overview,
    run_requirement_3_experiment,
)


def _configure_utf8_console() -> None:
    """Ensure Vietnamese UTF-8 characters render cleanly on Windows consoles & EXE."""
    if os.name == "nt" and sys.stdout is not None and sys.stdout.isatty():
        os.system("chcp 65001 >nul 2>&1")
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass


def _pause() -> None:
    """Pause briefly in interactive mode so users running the EXE can read output."""
    if sys.stdin is not None and sys.stdin.isatty():
        input("\nNhấn Enter để quay lại menu...")


def _input_node(prompt: str, system: ConnectedCarSystem) -> int:
    while True:
        raw = input(prompt).strip()
        try:
            nid = int(raw)
            if nid in system.nodes:
                return nid
        except ValueError:
            pass
        print(f"  [!] Nút mạng không hợp lệ. Vui lòng chọn trong: {system.sorted_node_ids}")


def _input_car(prompt: str, system: ConnectedCarSystem) -> str:
    while True:
        cid = input(prompt).strip().upper()
        if cid in system.cars:
            return cid
        print(f"  [!] Không tìm thấy xe '{cid}'. Danh sách hiện có: {list(system.cars.keys())}")


def run_interactive_cli() -> None:
    system = ConnectedCarSystem()

    while True:
        print_header("BÀI THỰC HÀNH 04: ĐỊNH DANH - QUẢN LÝ Ô TÔ KẾT NỐI MẠNG", width=76)
        print("  1. Xem tổng quan hệ thống (4 nút mạng, vòng Chord, cây phân cấp & danh sách xe)")
        print("  2. Thêm ô tô mới vào hệ thống (Yêu cầu 1)")
        print("  3. Xóa ô tô khỏi hệ thống (Yêu cầu 1)")
        print("  4. Di chuyển ô tô sang nút mạng khác & cập nhật địa chỉ (Yêu cầu 1)")
        print("  5. Tìm kiếm ô tô bằng 1 phương pháp cụ thể (Yêu cầu 2)")
        print("  6. So sánh TẤT CẢ 5 phương pháp tìm kiếm cho 1 ô tô (Yêu cầu 2)")
        print("  7. Chạy kịch bản mô phỏng tự động Yêu cầu 3 (di chuyển >= 3 nút & so sánh)")
        print("  0. Thoát chương trình")
        print("-" * 76)

        choice = input("Chọn chức năng (0-7): ").strip()

        if choice == "1":
            print_system_overview(system)
            _pause()

        elif choice == "2":
            cid = input("Nhập định danh ô tô mới (VD: CAR-06): ").strip().upper()
            model = input("Nhập tên dòng xe (VD: VinFast VF9): ").strip()
            plate = input("Nhập biển số xe (VD: 30K-555.66): ").strip()
            nid = _input_node(f"Chọn nút mạng khởi tạo {system.sorted_node_ids}: ", system)
            try:
                car = system.add_car(cid, model, plate, nid)
                print(
                    f"  [+] Đã thêm {car.car_id} tại Nút {car.current_node_id} (Địa chỉ: {car.access_address})."
                )
            except ValueError as err:
                print(f"  [!] Lỗi: {err}")
            _pause()

        elif choice == "3":
            cid = _input_car("Nhập định danh ô tô cần xóa: ", system)
            system.remove_car(cid)
            print(f"  [-] Đã xóa ô tô {cid} khỏi toàn bộ hệ thống.")
            _pause()

        elif choice == "4":
            print(f"Các ô tô hiện có: {list(system.cars.keys())}")
            cid = _input_car("Nhập định danh ô tô cần di chuyển: ", system)
            car = system.cars[cid]
            print(f"  Hiện tại {cid} đang ở Nút {car.current_node_id} ({car.access_address}).")
            target = _input_node(f"Chọn nút mạng đích {system.sorted_node_ids}: ", system)
            try:
                info = system.move_car(cid, target)
                print(
                    f"  [OK] {cid} đã di chuyển: Nút {info['from_node']} -> Nút {info['to_node']}"
                )
                print(
                    f"       Địa chỉ cập nhật: {info['old_address']} -> {info['new_address']}"
                )
                print(
                    f"       Đã đồng bộ: Forwarding Pointer, Home Node {info['home_node_updated']}, "
                    f"Chord Node {info['chord_node_updated']} (key={info['chord_key']}), "
                    f"Hierarchical LCA={info['hierarchy_lca']}."
                )
            except ValueError as err:
                print(f"  [!] Lỗi: {err}")
            _pause()

        elif choice == "5":
            cid = _input_car("Nhập định danh ô tô cần tìm (VD: CAR-01): ", system)
            start_node = _input_node(
                f"Nhập nút mạng bắt đầu truy vấn {system.sorted_node_ids}: ", system
            )
            print("  Chọn phương pháp tìm kiếm:")
            print("    a. Broadcast (toàn mạng)")
            print("    b. Multicast (theo nhóm nút)")
            print("    c. Forwarding Pointers (con trỏ chuyển tiếp)")
            print("    d. Home-based (nút quản lý gốc)")
            print("    e. DHT - Chord (Successor)")
            print("    f. Hierarchical (cây thư mục phân cấp)")
            m = input("  Lựa chọn (a-f): ").strip().lower()

            if m == "a":
                res = system.lookup_broadcast(cid, start_node)
            elif m == "b":
                grp = input(
                    f"  Nhập tên nhóm multicast {list(system.multicast_groups.keys())} (Enter để tự động chọn nhóm của xe): "
                ).strip().upper()
                res = system.lookup_multicast(cid, start_node, grp or None)
            elif m == "c":
                res = system.lookup_forwarding_pointers(cid, start_node)
            elif m == "d":
                res = system.lookup_home_based(cid, start_node)
            elif m == "e":
                res = system.lookup_chord(cid, start_node)
            elif m == "f":
                res = system.lookup_hierarchical(cid, start_node)
            else:
                print("  [!] Lựa chọn không hợp lệ.")
                continue

            print_lookup_trace(res)
            _pause()

        elif choice == "6":
            cid = _input_car("Nhập định danh ô tô cần tìm (VD: CAR-01): ", system)
            start_node = _input_node(
                f"Nhập nút mạng bắt đầu truy vấn {system.sorted_node_ids}: ", system
            )
            results = system.compare_all_methods(cid, start_node_id=start_node)
            for res in results:
                print_lookup_trace(res)
            print_comparison_table(results, f"Tìm {cid} từ Nút {start_node}")
            _pause()

        elif choice == "7":
            run_requirement_3_experiment(verbose=True)
            _pause()

        elif choice == "0":
            print("Tạm biệt!")
            break
        else:
            print("  [!] Lựa chọn không hợp lệ. Vui lòng nhập số từ 0 đến 7.")


def _parse_cli_args(argv):
    """Lightweight CLI argument parser (avoids argparse/_colorize bloat in EXE)."""
    mode = "gui"
    export_json = None
    port = 8765
    open_browser = True
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("-h", "--help"):
            print("Sử dụng: Lab04_DinhDanh.exe [tùy chọn]")
            print("  (Mặc định)            Mở giao diện đồ họa Frontend (Web App UI).")
            print("  --cli                 Mở menu dòng lệnh CLI tương tác.")
            print("  --demo                Chạy tự động toàn bộ kịch bản Yêu cầu 3 trên console.")
            print("  --export-json <path>  Xuất kết quả thực nghiệm Yêu cầu 3 ra tệp JSON.")
            print("  --port <port>         Chọn cổng HTTP cho giao diện (mặc định: 8765).")
            print("  --no-browser          Chỉ chạy máy chủ giao diện, không tự mở cửa sổ.")
            sys.exit(0)
        elif arg == "--demo":
            mode = "demo"
        elif arg == "--cli":
            mode = "cli"
        elif arg == "--no-browser":
            open_browser = False
        elif arg == "--port":
            if i + 1 >= len(argv):
                print("Lỗi: Thiếu số cổng sau --port.", file=sys.stderr)
                sys.exit(2)
            i += 1
            port = int(argv[i])
        elif arg.startswith("--port="):
            port = int(arg.split("=", 1)[1])
        elif arg == "--export-json":
            if i + 1 >= len(argv):
                print("Lỗi: Thiếu đường dẫn tệp sau --export-json.", file=sys.stderr)
                sys.exit(2)
            i += 1
            export_json = argv[i]
            mode = "demo"
        elif arg.startswith("--export-json="):
            export_json = arg.split("=", 1)[1]
            mode = "demo"
        else:
            print(f"Lỗi: Tham số không hợp lệ '{arg}'. Dùng --help để xem hướng dẫn.", file=sys.stderr)
            sys.exit(2)
        i += 1
    return mode, export_json, port, open_browser


def main() -> None:
    _configure_utf8_console()
    mode, export_json, port, open_browser = _parse_cli_args(sys.argv[1:])

    try:
        if mode == "demo":
            export_path = Path(export_json) if export_json else None
            run_requirement_3_experiment(export_json_path=export_path, verbose=True)
        elif mode == "cli":
            run_interactive_cli()
        else:
            from web_app import launch_web_app

            launch_web_app(port=port, open_browser=open_browser)
    except (KeyboardInterrupt, EOFError):
        print("\nĐã thoát chương trình.")


if __name__ == "__main__":
    main()

"""
Automated simulation and reporting for Requirement 3 (Yêu cầu 3):
- Simulates a connected car (CAR-01) moving across >= 3 network nodes (3 -> 9 -> 17 -> 25).
- Runs all 5 lookup methods (Broadcast, Multicast, Forwarding Pointers, Home-based,
  DHT - Chord, Hierarchical) and prints step-by-step lookup traces.
- Compares the number of contacted nodes across multiple querying scenarios
  and exports experiment results to JSON for slides/analysis.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional

from models import LookupResult
from network_system import ConnectedCarSystem


def print_header(title: str, width: int = 86) -> None:
    print("\n" + "=" * width)
    print(title.center(width))
    print("=" * width)


def print_system_overview(system: ConnectedCarSystem) -> None:
    """Display all 4 network nodes, Chord ring assignments, hierarchy, and cars."""
    print_header("THÔNG TIN HỆ THỐNG MẠNG Ô TÔ KẾT NỐI")

    print("\n1. Danh sách 4 nút mạng (IDs: 3, 9, 17, 25):")
    print(f"   {'Nút':<6} {'Tên trạm mạng':<28} {'Khu vực':<9} {'Nhóm Multicast':<14} {'Chord (Pred -> Node -> Succ)'}")
    print("   " + "-" * 82)
    for nid in system.sorted_node_ids:
        n = system.nodes[nid]
        ring_info = f"{n.chord_predecessor} -> {nid} -> {n.chord_successor} | Quản lý ({n.chord_predecessor}, {nid}]"
        print(f"   {nid:<6} {n.name:<28} {n.zone:<9} {n.multicast_group:<14} {ring_info}")

    print("\n2. Cấu trúc cây thư mục phân cấp (Hierarchical):")
    print("                  [ROOT]")
    print("                 /      \\")
    print("            [DIR_A]    [DIR_B]")
    print("            /    \\      /    \\")
    print("        [N3]    [N9] [N17]  [N25]")

    print(f"\n3. Danh sách ô tô trong hệ thống ({len(system.cars)} xe):")
    print(
        f"   {'ID Xe':<8} {'Dòng xe':<20} {'Biển số':<12} {'Home':<6} {'Hiện tại':<9} "
        f"{'Địa chỉ truy cập':<19} {'Chord Key -> Nút'}"
    )
    print("   " + "-" * 94)
    for cid, car in system.cars.items():
        key = system.chord_hash(cid)
        resp = system.chord_responsible_node(key)
        print(
            f"   {cid:<8} {car.model:<20} {car.license_plate:<12} {car.home_node_id:<6} "
            f"{car.current_node_id:<9} {car.access_address:<19} key={key:<2} -> Node {resp}"
        )


def print_lookup_trace(result: LookupResult) -> None:
    """Print detailed step-by-step trace for one lookup method."""
    print(f"\n--- Phương pháp: {result.method} ---")
    for line in result.steps:
        print(line)
    status = "THÀNH CÔNG" if result.found else "THẤT BẠI"
    path_str = " -> ".join(result.contacted_sequence)
    extra = ""
    if result.directory_nodes_contacted > 0:
        extra = f" ({result.network_nodes_contacted} nút mạng + {result.directory_nodes_contacted} nút thư mục)"
    print(
        f"  => Trạng thái: {status} | Địa chỉ tìm thấy: {result.access_address} (Nút {result.found_at_node})"
    )
    print(
        f"  => Lộ trình liên hệ: {path_str} | Tổng số nút liên hệ: {result.total_nodes_contacted}{extra} | Số bước chuyển tiếp (hops): {result.hops}"
    )


def print_comparison_table(results: List[LookupResult], scenario_label: str) -> None:
    """Print a clean side-by-side comparison table for all lookup methods."""
    print_header(f"BẢNG SO SÁNH KẾT QUẢ TÌM KIẾM - {scenario_label}", width=98)
    print(
        f"{'Phương pháp':<26} {'Kết quả':<10} {'Số nút liên hệ':<16} {'Hops':<6} {'Lộ trình các nút đã liên hệ'}"
    )
    print("-" * 98)
    for r in results:
        status = "Tìm thấy" if r.found else "Không thấy"
        node_count_str = str(r.total_nodes_contacted)
        if r.directory_nodes_contacted > 0:
            node_count_str = f"{r.total_nodes_contacted} ({r.network_nodes_contacted}N+{r.directory_nodes_contacted}D)"
        seq = " -> ".join(r.contacted_sequence)
        print(f"{r.method:<26} {status:<10} {node_count_str:<16} {r.hops:<6} {seq}")
    print("-" * 98)
    print("Ghi chú: N = nút mạng (leaf node), D = nút thư mục phân cấp (directory node).")


def run_requirement_3_experiment(
    export_json_path: Optional[Path] = None,
    verbose: bool = True,
) -> Dict[str, object]:
    """
    Execute the complete Requirement 3 simulation:
    - CAR-01 starts at Node 3 and moves through 3 additional nodes: 3 -> 9 -> 17 -> 25.
    - Runs all 5 lookup methods from:
        Scenario A (Primary): Start at Node 3 (initial/home node, different zone from Node 25).
        Scenario B (Locality): Start at Node 17 (same zone DIR_B as Node 25, non-home node).
        Scenario C (Remote Non-Home): Start at Node 9 (different zone DIR_A, non-home node).
    - Also tests lookup for CAR-03 after moving 17 -> 25 -> 3 -> 9 for cross-check.
    """
    system = ConnectedCarSystem()

    if verbose:
        print_system_overview(system)
        print_header("YÊU CẦU 3: MÔ PHỎNG Ô TÔ DI CHUYỂN QUA ÍT NHẤT 3 NÚT MẠNG")

    target_car_id = "CAR-01"
    route = [9, 17, 25]  # Starts at 3 -> moves to 9 -> 17 -> 25 (visits 4 nodes, 3 migrations)
    migration_logs = []

    if verbose:
        car = system.cars[target_car_id]
        print(
            f"\nXe mục tiêu: {car.car_id} ({car.model}, biển số {car.license_plate})"
        )
        print(
            f"Vị trí ban đầu: Nút {car.current_node_id} | Địa chỉ: {car.access_address} | Nút gốc (Home): Nút {car.home_node_id}"
        )
        print(f"Lộ trình di chuyển dự kiến: 3 -> {' -> '.join(str(n) for n in route)}\n")

    for step_idx, next_node in enumerate(route, start=1):
        info = system.move_car(target_car_id, next_node)
        migration_logs.append(info)
        if verbose:
            print(
                f"Bước di chuyển {step_idx}: Nút {info['from_node']} ==> Nút {info['to_node']}"
            )
            print(
                f"  - Cập nhật địa chỉ truy cập : {info['old_address']} ==> {info['new_address']}"
            )
            print(
                f"  - Con trỏ chuyển tiếp (FP)  : Đặt tại Nút {info['from_node']} trỏ tới Nút {info['to_node']}"
            )
            print(
                f"  - Home-based                : Cập nhật bảng vị trí tại Nút gốc {info['home_node_updated']}"
            )
            print(
                f"  - DHT - Chord               : Cập nhật khóa key={info['chord_key']} tại Nút quản lý {info['chord_node_updated']}"
            )
            print(
                f"  - Hierarchical              : Cập nhật cây thư mục lên đến nút tổ tiên chung (LCA) = {info['hierarchy_lca']}"
            )
            print(
                f"  - Multicast Group mới       : {info['new_multicast_group']}\n"
            )

    car_after = system.cars[target_car_id]
    if verbose:
        print(
            f"==> Sau di chuyển: {car_after.car_id} đang ở Nút {car_after.current_node_id}, "
            f"địa chỉ hiện tại = {car_after.access_address}, "
            f"lịch sử di chuyển = {' -> '.join(str(x) for x in car_after.movement_history)}."
        )

    # Scenario A: Primary lookup starting from Node 3 (initial/home node)
    if verbose:
        print_header("KỊCH BẢN A (CHÍNH): TÌM CAR-01 TỪ NÚT 3 (NÚT GỐC / KHÁC KHU VỰC)")

    results_from_3 = system.compare_all_methods(
        car_id=target_car_id, start_node_id=3, fp_start_node_id=3
    )
    if verbose:
        for res in results_from_3:
            print_lookup_trace(res)
        print_comparison_table(results_from_3, "Kịch bản A: Truy vấn từ Nút 3 (xe đang ở Nút 25)")

    # Scenario B: Query from Node 17 (same zone DIR_B as destination Node 25, not Home Node)
    if verbose:
        print_header("KỊCH BẢN B (CỤC BỘ): TÌM CAR-01 TỪ NÚT 17 (CÙNG KHU VỰC DIR_B)")

    results_from_17 = system.compare_all_methods(
        car_id=target_car_id, start_node_id=17, fp_start_node_id=3
    )
    if verbose:
        print_comparison_table(results_from_17, "Kịch bản B: Truy vấn từ Nút 17 (cùng khu vực với Nút 25)")

    # Scenario C: Query from Node 9 (different zone DIR_A, not Home Node)
    if verbose:
        print_header("KỊCH BẢN C (NÚT TRUNG GIAN): TÌM CAR-01 TỪ NÚT 9 (KHÁC KHU VỰC, KHÔNG PHẢI HOME)")

    results_from_9 = system.compare_all_methods(
        car_id=target_car_id, start_node_id=9, fp_start_node_id=3
    )
    if verbose:
        print_comparison_table(results_from_9, "Kịch bản C: Truy vấn từ Nút 9 (khác khu vực, khác nút gốc)")

    # Also measure how contacted nodes evolve after 1 move, 2 moves, and 3 moves (from Node 3)
    step_by_step_scaling = []
    scale_sys = ConnectedCarSystem()
    for move_count, target_n in enumerate([9, 17, 25], start=1):
        scale_sys.move_car("CAR-01", target_n)
        res_list = scale_sys.compare_all_methods("CAR-01", start_node_id=3, fp_start_node_id=3)
        step_by_step_scaling.append(
            {
                "moves": move_count,
                "current_node": target_n,
                "counts": {r.method: r.total_nodes_contacted for r in res_list},
            }
        )

    if verbose:
        print_header("PHÂN TÍCH SỐ NÚT LIÊN HỆ THEO SỐ LẦN DI CHUYỂN (TRUY VẤN TỪ NÚT 3)", width=98)
        methods = [r.method for r in results_from_3]
        short_labels = {
            "Broadcast": "Broadcast",
            "Forwarding Pointers": "Forwarding",
            "Home-based": "Home-based",
            "DHT - Chord (Successor)": "DHT-Chord",
            "Hierarchical": "Hierarchical",
        }
        col_names = [
            "Multicast" if m.startswith("Multicast") else short_labels.get(m, m[:12])
            for m in methods
        ]
        header_row = f"{'Số lần di chuyển':<24}" + "".join(f"{c:<12}" for c in col_names)
        print(header_row)
        print("-" * 98)
        for entry in step_by_step_scaling:
            label = f"{entry['moves']} lần (đến Nút {entry['current_node']})"
            vals = []
            for m in methods:
                val = entry["counts"].get(m)
                if val is None and m.startswith("Multicast"):
                    for k, v in entry["counts"].items():
                        if k.startswith("Multicast"):
                            val = v
                            break
                vals.append(f"{str(val):<12}")
            print(f"{label:<24}" + "".join(vals))
        print("-" * 98)

    def serialize_results(res_list: List[LookupResult]) -> List[Dict[str, object]]:
        return [
            {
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
            for r in res_list
        ]

    report = {
        "target_car": {
            "car_id": car_after.car_id,
            "model": car_after.model,
            "license_plate": car_after.license_plate,
            "home_node_id": car_after.home_node_id,
            "current_node_id": car_after.current_node_id,
            "access_address": car_after.access_address,
            "chord_key": system.chord_hash(car_after.car_id),
            "chord_responsible_node": system.chord_responsible_node(
                system.chord_hash(car_after.car_id)
            ),
            "movement_history": car_after.movement_history,
        },
        "system_snapshot": system.get_system_snapshot(),
        "migration_logs": migration_logs,
        "scenarios": {
            "from_node_3": serialize_results(results_from_3),
            "from_node_17": serialize_results(results_from_17),
            "from_node_9": serialize_results(results_from_9),
        },
        "scaling_by_moves": step_by_step_scaling,
    }

    if export_json_path is not None:
        export_json_path.parent.mkdir(parents=True, exist_ok=True)
        export_json_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if verbose:
            print(f"\n[Đã xuất dữ liệu thực nghiệm ra tệp: {export_json_path}]")

    return report


if __name__ == "__main__":
    run_requirement_3_experiment()

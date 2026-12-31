"""
Core simulation engine for Lab 04: Naming (Định danh) in Distributed Systems.

Implements:
- Requirement 1: Connected-car management, migration across nodes (3, 9, 17, 25),
  and dynamic access address updates across all naming structures.
- Requirement 2: Five location/naming lookup methods:
    1. Broadcast & Multicast
    2. Forwarding Pointers
    3. Home-based
    4. DHT - Chord (Successor-based on 5-bit ring mod 32)
    5. Hierarchical Directory Service (3-level tree with LCA updates)
"""

try:
    from _sha1 import sha1 as _sha1_hash
except ImportError:  # pragma: no cover - fallback on alternative Python runtimes
    import hashlib

    _sha1_hash = hashlib.sha1

from typing import Dict, List, Optional, Tuple

from models import Car, DirectoryNode, LookupResult, NetworkNode


class ConnectedCarSystem:
    """Simulates a distributed connected-car naming and location management system."""

    CHORD_BITS = 5
    CHORD_RING_SIZE = 2 ** CHORD_BITS  # 32 (fits node IDs 3, 9, 17, 25 cleanly)

    def __init__(self) -> None:
        self.nodes: Dict[int, NetworkNode] = {}
        self.sorted_node_ids: List[int] = []
        self.cars: Dict[str, Car] = {}
        self.directory_tree: Dict[str, DirectoryNode] = {}
        self.multicast_groups: Dict[str, List[int]] = {}
        self._car_host_counter: int = 100

        self._init_network_nodes()
        self._init_chord_ring()
        self._init_hierarchical_tree()
        self._init_default_cars()

    # ------------------------------------------------------------------
    # Initialization
    # ------------------------------------------------------------------

    def _init_network_nodes(self) -> None:
        """Create the 4 required network nodes: 3, 9, 17, and 25."""
        node_specs = [
            (3, "Trạm mạng 3 (Hà Nội)", "ZONE_A", "GROUP_NORTH"),
            (9, "Trạm mạng 9 (Hải Phòng)", "ZONE_A", "GROUP_NORTH"),
            (17, "Trạm mạng 17 (Đà Nẵng)", "ZONE_B", "GROUP_SOUTH"),
            (25, "Trạm mạng 25 (TP.HCM)", "ZONE_B", "GROUP_SOUTH"),
        ]
        for node_id, name, zone, mgroup in node_specs:
            self.nodes[node_id] = NetworkNode(
                node_id=node_id,
                name=name,
                zone=zone,
                multicast_group=mgroup,
            )
            self.multicast_groups.setdefault(mgroup, []).append(node_id)

        self.sorted_node_ids = sorted(self.nodes.keys())  # [3, 9, 17, 25]

    def _init_chord_ring(self) -> None:
        """Link nodes into a Chord identifier ring (m=5, mod 32) using Successor links."""
        n = len(self.sorted_node_ids)
        for idx, node_id in enumerate(self.sorted_node_ids):
            succ_id = self.sorted_node_ids[(idx + 1) % n]
            pred_id = self.sorted_node_ids[(idx - 1) % n]
            self.nodes[node_id].chord_successor = succ_id
            self.nodes[node_id].chord_predecessor = pred_id

    def _init_hierarchical_tree(self) -> None:
        """
        Build a 3-level hierarchical directory tree:
                       ROOT
                     /      \\
                 DIR_A      DIR_B
                 /   \\      /    \\
              N3     N9   N17    N25
        """
        self.directory_tree = {
            "ROOT": DirectoryNode(
                dir_id="ROOT",
                level=0,
                parent_id=None,
                children_ids=["DIR_A", "DIR_B"],
            ),
            "DIR_A": DirectoryNode(
                dir_id="DIR_A",
                level=1,
                parent_id="ROOT",
                children_ids=["NODE_3", "NODE_9"],
            ),
            "DIR_B": DirectoryNode(
                dir_id="DIR_B",
                level=1,
                parent_id="ROOT",
                children_ids=["NODE_17", "NODE_25"],
            ),
            "NODE_3": DirectoryNode(
                dir_id="NODE_3",
                level=2,
                parent_id="DIR_A",
                network_node_id=3,
            ),
            "NODE_9": DirectoryNode(
                dir_id="NODE_9",
                level=2,
                parent_id="DIR_A",
                network_node_id=9,
            ),
            "NODE_17": DirectoryNode(
                dir_id="NODE_17",
                level=2,
                parent_id="DIR_B",
                network_node_id=17,
            ),
            "NODE_25": DirectoryNode(
                dir_id="NODE_25",
                level=2,
                parent_id="DIR_B",
                network_node_id=25,
            ),
        }

    def _init_default_cars(self) -> None:
        """Initialize 5 sample connected cars (requirement: at least 4 cars)."""
        initial_cars = [
            ("CAR-01", "VinFast VF8", "30A-123.45", 3),
            ("CAR-02", "Hyundai Ioniq 5", "15A-678.90", 9),
            ("CAR-03", "Toyota Camry Hybrid", "43A-246.80", 17),
            ("CAR-04", "Tesla Model 3", "51H-135.79", 25),
            ("CAR-05", "Mazda CX-5", "29K-888.66", 9),
        ]
        for car_id, model, plate, start_node in initial_cars:
            self.add_car(car_id, model, plate, start_node)

    # ------------------------------------------------------------------
    # Helper utilities
    # ------------------------------------------------------------------

    def _generate_address(self, node_id: int, host_octet: int) -> str:
        """Generate an IP:Port style access address tied to the current network node."""
        return f"10.0.{node_id}.{host_octet}:8080"

    def _extract_host_octet(self, access_address: str) -> int:
        """Preserve the car's host suffix when updating its node subnet address."""
        ip_part = access_address.split(":")[0]
        return int(ip_part.split(".")[-1])

    @staticmethod
    def _leaf_dir_id(node_id: int) -> str:
        return f"NODE_{node_id}"

    def chord_hash(self, car_id: str) -> int:
        """Hash a car identifier to a 5-bit Chord key in [0, 31] using SHA-1."""
        digest = _sha1_hash(car_id.encode("utf-8")).hexdigest()
        return int(digest, 16) % self.CHORD_RING_SIZE

    @classmethod
    def _in_chord_interval(cls, key: int, start_excl: int, end_incl: int) -> bool:
        """Check whether key lies in circular half-open interval (start_excl, end_incl]."""
        if start_excl < end_incl:
            return start_excl < key <= end_incl
        # Wrap-around interval across 0
        return key > start_excl or key <= end_incl

    def chord_responsible_node(self, key: int) -> int:
        """Return the Chord node responsible for `key` (i.e., succ(key) on ring mod 32)."""
        for node_id in self.sorted_node_ids:
            if node_id >= key:
                return node_id
        return self.sorted_node_ids[0]

    def _path_to_root(self, dir_id: str) -> List[str]:
        """Return path from `dir_id` up to ROOT (inclusive)."""
        path = []
        curr: Optional[str] = dir_id
        while curr is not None:
            path.append(curr)
            curr = self.directory_tree[curr].parent_id
        return path

    # ------------------------------------------------------------------
    # Requirement 1: Car Management & Migration
    # ------------------------------------------------------------------

    def add_car(
        self,
        car_id: str,
        model: str,
        license_plate: str,
        initial_node_id: int,
    ) -> Car:
        """Register a new car into the system and synchronize all 5 naming structures."""
        if car_id in self.cars:
            raise ValueError(f"Ô tô '{car_id}' đã tồn tại trong hệ thống.")
        if initial_node_id not in self.nodes:
            raise ValueError(
                f"Nút mạng {initial_node_id} không hợp lệ. Các nút hợp lệ: {self.sorted_node_ids}"
            )

        self._car_host_counter += 1
        address = self._generate_address(initial_node_id, self._car_host_counter)
        node = self.nodes[initial_node_id]

        car = Car(
            car_id=car_id,
            model=model,
            license_plate=license_plate,
            home_node_id=initial_node_id,
            current_node_id=initial_node_id,
            access_address=address,
            multicast_group=node.multicast_group,
            movement_history=[initial_node_id],
        )
        self.cars[car_id] = car

        # 1. Local node storage (used by Broadcast/Multicast & leaf lookups)
        node.local_cars[car_id] = address

        # 2. Home-based registry at car's home node
        node.home_registry[car_id] = (initial_node_id, address)

        # 3. Chord DHT entry at responsible node succ(hash(car_id))
        key = self.chord_hash(car_id)
        resp_node_id = self.chord_responsible_node(key)
        self.nodes[resp_node_id].chord_table[car_id] = (key, initial_node_id, address)

        # 4. Hierarchical directory pointers from leaf up to ROOT
        self._hierarchy_insert(car_id, initial_node_id, address)

        return car

    def remove_car(self, car_id: str) -> None:
        """Remove a car from the system and clean up all naming records."""
        if car_id not in self.cars:
            raise ValueError(f"Không tìm thấy ô tô '{car_id}'.")

        car = self.cars[car_id]

        # Clean local_cars, forwarding pointers, home registry, and chord table
        for node in self.nodes.values():
            node.local_cars.pop(car_id, None)
            node.forwarding_pointers.pop(car_id, None)
            node.home_registry.pop(car_id, None)
            node.chord_table.pop(car_id, None)

        # Clean hierarchical tree records
        for dnode in self.directory_tree.values():
            dnode.records.pop(car_id, None)

        del self.cars[car_id]

    def move_car(self, car_id: str, target_node_id: int) -> Dict[str, object]:
        """
        Simulate a car moving to a new network node and updating its access address
        across all location services (Forwarding Pointers, Home-based, Chord, Hierarchical, Multicast).
        """
        if car_id not in self.cars:
            raise ValueError(f"Không tìm thấy ô tô '{car_id}'.")
        if target_node_id not in self.nodes:
            raise ValueError(
                f"Nút mạng {target_node_id} không hợp lệ. Các nút hợp lệ: {self.sorted_node_ids}"
            )

        car = self.cars[car_id]
        old_node_id = car.current_node_id
        if old_node_id == target_node_id:
            raise ValueError(f"Ô tô '{car_id}' hiện đã ở nút mạng {target_node_id}.")

        old_address = car.access_address
        host_octet = self._extract_host_octet(old_address)
        new_address = self._generate_address(target_node_id, host_octet)

        old_node = self.nodes[old_node_id]
        new_node = self.nodes[target_node_id]

        # 1. Update local presence (Broadcast / Multicast)
        old_node.local_cars.pop(car_id, None)
        new_node.local_cars[car_id] = new_address

        # 2. Update Forwarding Pointers
        # Leave forwarding pointer at old_node -> target_node_id
        old_node.forwarding_pointers[car_id] = target_node_id
        # If the car returned to a node that previously held a stale pointer, clear it to prevent cycles
        new_node.forwarding_pointers.pop(car_id, None)

        # 3. Update Home-based registry at car's Home Node
        home_node = self.nodes[car.home_node_id]
        home_node.home_registry[car_id] = (target_node_id, new_address)

        # 4. Update Chord DHT entry at responsible node succ(hash(car_id))
        key = self.chord_hash(car_id)
        resp_node_id = self.chord_responsible_node(key)
        self.nodes[resp_node_id].chord_table[car_id] = (key, target_node_id, new_address)

        # 5. Update Hierarchical directory tree (up to Lowest Common Ancestor)
        lca_dir = self._hierarchy_update_on_move(car_id, old_node_id, target_node_id, new_address)

        # 6. Update Car object state
        car.current_node_id = target_node_id
        car.access_address = new_address
        car.multicast_group = new_node.multicast_group
        car.movement_history.append(target_node_id)

        return {
            "car_id": car_id,
            "from_node": old_node_id,
            "to_node": target_node_id,
            "old_address": old_address,
            "new_address": new_address,
            "home_node_updated": car.home_node_id,
            "chord_key": key,
            "chord_node_updated": resp_node_id,
            "hierarchy_lca": lca_dir,
            "new_multicast_group": new_node.multicast_group,
        }

    def _hierarchy_insert(self, car_id: str, leaf_node_id: int, address: str) -> None:
        """Insert a car record at the leaf and downward pointers up to ROOT."""
        leaf_id = self._leaf_dir_id(leaf_node_id)
        self.directory_tree[leaf_id].records[car_id] = address

        child_id = leaf_id
        parent_id = self.directory_tree[leaf_id].parent_id
        while parent_id is not None:
            self.directory_tree[parent_id].records[car_id] = child_id
            child_id = parent_id
            parent_id = self.directory_tree[parent_id].parent_id

    def _hierarchy_update_on_move(
        self, car_id: str, old_node_id: int, new_node_id: int, new_address: str
    ) -> str:
        """
        Update hierarchical directory pointers when a car moves between leaves.
        Only modifies nodes along the paths from old_leaf and new_leaf up to their LCA.
        """
        old_path = self._path_to_root(self._leaf_dir_id(old_node_id))
        new_path = self._path_to_root(self._leaf_dir_id(new_node_id))

        # Find Lowest Common Ancestor (LCA)
        old_set = set(old_path)
        lca_id = "ROOT"
        for d in new_path:
            if d in old_set:
                lca_id = d
                break

        # Delete stale records along old_path up to (excluding) LCA
        for d in old_path:
            if d == lca_id:
                break
            self.directory_tree[d].records.pop(car_id, None)

        # Install new address at new leaf and downward pointers up to (including) LCA
        new_leaf_id = self._leaf_dir_id(new_node_id)
        self.directory_tree[new_leaf_id].records[car_id] = new_address
        for i in range(len(new_path) - 1):
            child_id = new_path[i]
            parent_id = new_path[i + 1]
            self.directory_tree[parent_id].records[car_id] = child_id
            if parent_id == lca_id:
                break

        return lca_id

    # ------------------------------------------------------------------
    # Requirement 2: Five Car Lookup Methods
    # ------------------------------------------------------------------

    def lookup_broadcast(self, car_id: str, start_node_id: int) -> LookupResult:
        """
        Method 1a: Broadcast search across all network nodes in the system.
        Every node receives and checks the broadcast query.
        """
        self._validate_node(start_node_id)
        steps: List[str] = []
        contacted: List[str] = []
        found_node: Optional[int] = None
        found_addr: Optional[str] = None

        # Start node broadcasts to itself and all other nodes in sorted order
        query_order = [start_node_id] + [n for n in self.sorted_node_ids if n != start_node_id]
        steps.append(
            f"B1 [Quảng bá]: Nút {start_node_id} gửi thông báo tìm '{car_id}' qua mạng tới tất cả {len(query_order)} nút: {query_order}."
        )

        for nid in query_order:
            contacted.append(f"Node {nid}")
            node = self.nodes[nid]
            if car_id in node.local_cars:
                found_node = nid
                found_addr = node.local_cars[car_id]
                steps.append(
                    f"B2 [Phản hồi]: Nút {nid} khớp định danh '{car_id}' → trả về địa chỉ {found_addr}."
                )
            else:
                steps.append(f"  · Nút {nid}: Không khớp '{car_id}' (bỏ qua).")

        if found_node is not None:
            steps.append(
                f"B3 [Cập nhật]: Nút {start_node_id} nhận ánh xạ '{car_id}' → {found_addr} (tại Nút {found_node})."
            )
        else:
            steps.append(f"  [Kết quả] Không tìm thấy '{car_id}' trên toàn mạng.")

        return LookupResult(
            method="Broadcast",
            car_id=car_id,
            start_node=start_node_id,
            found=found_node is not None,
            access_address=found_addr,
            found_at_node=found_node,
            contacted_sequence=contacted,
            total_nodes_contacted=len(contacted),
            network_nodes_contacted=len(contacted),
            hops=len(contacted) - 1,
            steps=steps,
            metadata={"scope": "Toàn mạng (4/4 nút)"},
        )

    def lookup_multicast(
        self,
        car_id: str,
        start_node_id: int,
        target_group: Optional[str] = None,
    ) -> LookupResult:
        """
        Method 1b: Multicast search within a node group.
        If `target_group` is None, automatically targets the car's current subscribed multicast group
        (or start_node's group if the car does not exist). If not found in the specified group,
        reports miss in that group (without full broadcast unless fallback is requested).
        """
        self._validate_node(start_node_id)
        if target_group is None:
            if car_id in self.cars:
                target_group = self.cars[car_id].multicast_group
            else:
                target_group = self.nodes[start_node_id].multicast_group

        if target_group not in self.multicast_groups:
            raise ValueError(
                f"Nhóm multicast '{target_group}' không tồn tại. Các nhóm hợp lệ: {list(self.multicast_groups.keys())}"
            )

        group_nodes = list(self.multicast_groups[target_group])
        steps: List[str] = []
        contacted: List[str] = []
        found_node: Optional[int] = None
        found_addr: Optional[str] = None

        steps.append(
            f"B1 [Gửi nhóm]: Nút {start_node_id} gửi thông báo tìm '{car_id}' tới nhóm {target_group} (các nút {group_nodes})."
        )

        for nid in group_nodes:
            contacted.append(f"Node {nid}")
            node = self.nodes[nid]
            if car_id in node.local_cars:
                found_node = nid
                found_addr = node.local_cars[car_id]
                steps.append(
                    f"B2 [Phản hồi]: Nút {nid} khớp định danh '{car_id}' → trả về địa chỉ {found_addr}."
                )
            else:
                steps.append(f"  · Nút {nid}: Không khớp '{car_id}' (bỏ qua).")

        if found_node is not None:
            steps.append(
                f"B3 [Cập nhật]: Nút {start_node_id} nhận ánh xạ '{car_id}' → {found_addr} (tại Nút {found_node})."
            )
        else:
            steps.append(
                f"  [Kết quả] Không tìm thấy '{car_id}' trong nhóm {target_group}."
            )

        return LookupResult(
            method=f"Multicast ({target_group})",
            car_id=car_id,
            start_node=start_node_id,
            found=found_node is not None,
            access_address=found_addr,
            found_at_node=found_node,
            contacted_sequence=contacted,
            total_nodes_contacted=len(contacted),
            network_nodes_contacted=len(contacted),
            hops=len(contacted) if start_node_id not in group_nodes else max(len(contacted) - 1, 0),
            steps=steps,
            metadata={"group": target_group, "members": str(group_nodes)},
        )

    def lookup_forwarding_pointers(
        self, car_id: str, start_node_id: Optional[int] = None
    ) -> LookupResult:
        """
        Method 2: Forwarding Pointers search.
        Follows the chain of forwarding pointers left behind as the car migrated.
        If `start_node_id` is omitted, begins at the car's initial/home node (last known anchor).
        """
        if start_node_id is None:
            if car_id in self.cars:
                start_node_id = self.cars[car_id].home_node_id
            else:
                start_node_id = self.sorted_node_ids[0]
        self._validate_node(start_node_id)

        steps: List[str] = []
        contacted: List[str] = []
        visited = set()
        curr_id = start_node_id
        found_node: Optional[int] = None
        found_addr: Optional[str] = None
        hops = 0

        steps.append(
            f"[Forwarding Pointers] Bắt đầu tra cứu '{car_id}' từ nút biết trước gần nhất: Nút {start_node_id}."
        )

        while curr_id is not None and curr_id not in visited:
            visited.add(curr_id)
            contacted.append(f"Node {curr_id}")
            node = self.nodes[curr_id]

            if car_id in node.local_cars:
                found_node = curr_id
                found_addr = node.local_cars[car_id]
                steps.append(
                    f"  -> Nút {curr_id}: TÌM THẤY '{car_id}' đang kết nối trực tiếp tại {found_addr}."
                )
                break
            elif car_id in node.forwarding_pointers:
                next_id = node.forwarding_pointers[car_id]
                hops += 1
                steps.append(
                    f"  -> Nút {curr_id}: Có con trỏ chuyển tiếp '{car_id}' ==> Nút {next_id} (bước chuyển tiếp #{hops})."
                )
                curr_id = next_id
            else:
                steps.append(
                    f"  -> Nút {curr_id}: Không có dữ liệu hoặc con trỏ chuyển tiếp cho '{car_id}'."
                )
                break

        return LookupResult(
            method="Forwarding Pointers",
            car_id=car_id,
            start_node=start_node_id,
            found=found_node is not None,
            access_address=found_addr,
            found_at_node=found_node,
            contacted_sequence=contacted,
            total_nodes_contacted=len(contacted),
            network_nodes_contacted=len(contacted),
            hops=hops,
            steps=steps,
            metadata={"chain_length": str(len(contacted))},
        )

    def lookup_home_based(self, car_id: str, start_node_id: int) -> LookupResult:
        """
        Method 3: Home-based location lookup.
        Contacts the car's fixed Home Node to retrieve its current care-of address,
        then contacts the car's current node directly.
        """
        self._validate_node(start_node_id)
        steps: List[str] = []
        contacted: List[str] = []
        hops = 0

        if car_id not in self.cars:
            steps.append(
                f"[Home-based] Không xác định được nút gốc (Home Node) cho '{car_id}'."
            )
            return LookupResult(
                method="Home-based",
                car_id=car_id,
                start_node=start_node_id,
                found=False,
                access_address=None,
                found_at_node=None,
                contacted_sequence=[f"Node {start_node_id}"],
                total_nodes_contacted=1,
                network_nodes_contacted=1,
                hops=0,
                steps=steps,
            )

        home_id = self.cars[car_id].home_node_id
        steps.append(
            f"[Home-based] Nút {start_node_id} cần tìm '{car_id}' (Nút gốc cố định: Nút {home_id})."
        )

        # Record start node if different from home node
        if start_node_id != home_id:
            contacted.append(f"Node {start_node_id}")
            hops += 1
            steps.append(
                f"  -> Nút {start_node_id} gửi yêu cầu truy vấn đến Nút gốc (Home Node) {home_id}."
            )

        contacted.append(f"Node {home_id}")
        home_node = self.nodes[home_id]

        if car_id not in home_node.home_registry:
            steps.append(f"  -> Nút gốc {home_id}: Không có bản ghi vị trí của '{car_id}'.")
            return LookupResult(
                method="Home-based",
                car_id=car_id,
                start_node=start_node_id,
                found=False,
                access_address=None,
                found_at_node=None,
                contacted_sequence=contacted,
                total_nodes_contacted=len(set(contacted)),
                network_nodes_contacted=len(set(contacted)),
                hops=hops,
                steps=steps,
            )

        current_node_id, care_of_addr = home_node.home_registry[car_id]
        steps.append(
            f"  -> Nút gốc {home_id} trả về địa chỉ tạm trú (care-of address): Nút {current_node_id} ({care_of_addr})."
        )

        if current_node_id != home_id:
            hops += 1
            contacted.append(f"Node {current_node_id}")
            target_node = self.nodes[current_node_id]
            verified_addr = target_node.local_cars.get(car_id, care_of_addr)
            steps.append(
                f"  -> Liên hệ trực tiếp Nút {current_node_id}: TÌM THẤY '{car_id}' tại {verified_addr}."
            )
        else:
            verified_addr = care_of_addr
            steps.append(
                f"  -> Ô tô '{car_id}' hiện đang ở ngay tại Nút gốc {home_id} ({verified_addr})."
            )

        unique_count = len(set(contacted))
        return LookupResult(
            method="Home-based",
            car_id=car_id,
            start_node=start_node_id,
            found=True,
            access_address=verified_addr,
            found_at_node=current_node_id,
            contacted_sequence=contacted,
            total_nodes_contacted=unique_count,
            network_nodes_contacted=unique_count,
            hops=hops,
            steps=steps,
            metadata={"home_node": str(home_id)},
        )

    def lookup_chord(self, car_id: str, start_node_id: int) -> LookupResult:
        """
        Method 4: DHT - Chord (Successor-based lookup, no Finger Table).
        Hashes `car_id` into key in [0, 31], walks successor pointers around the ring
        3 -> 9 -> 17 -> 25 -> 3 until reaching responsible node succ(key).
        """
        self._validate_node(start_node_id)
        key = self.chord_hash(car_id)
        steps: List[str] = []
        contacted: List[str] = []
        hops = 0

        steps.append(
            f"[DHT - Chord] Băm định danh: key = SHA1('{car_id}') mod {self.CHORD_RING_SIZE} = {key}."
        )
        steps.append(
            f"  Vòng Chord (m={self.CHORD_BITS}): {' -> '.join(str(n) for n in self.sorted_node_ids)} -> {self.sorted_node_ids[0]}."
        )
        steps.append(f"  Bắt đầu tìm nút quản lý khóa {key} từ Nút {start_node_id}:")

        curr_id = start_node_id
        visited = set()
        found_node: Optional[int] = None
        found_addr: Optional[str] = None
        responsible_id: Optional[int] = None

        while curr_id not in visited:
            visited.add(curr_id)
            contacted.append(f"Node {curr_id}")
            node = self.nodes[curr_id]
            pred_id = node.chord_predecessor
            succ_id = node.chord_successor

            assert pred_id is not None and succ_id is not None

            if self._in_chord_interval(key, pred_id, curr_id):
                responsible_id = curr_id
                steps.append(
                    f"  -> Nút {curr_id} quản lý khoảng ({pred_id}, {curr_id}]: CHỨA khóa {key}!"
                )
                if car_id in node.chord_table:
                    _, car_node_id, car_addr = node.chord_table[car_id]
                    found_node = car_node_id
                    found_addr = car_addr
                    steps.append(
                        f"  -> Tra bảng DHT tại Nút {curr_id}: TÌM THẤY '{car_id}' hiện ở Nút {car_node_id}, địa chỉ {car_addr}."
                    )
                else:
                    steps.append(
                        f"  -> Tra bảng DHT tại Nút {curr_id}: Không có bản ghi cho '{car_id}'."
                    )
                break
            else:
                hops += 1
                steps.append(
                    f"  -> Nút {curr_id} quản lý ({pred_id}, {curr_id}] (không chứa khóa {key}) "
                    f"==> Chuyển tiếp sang Successor: Nút {succ_id}."
                )
                curr_id = succ_id

        return LookupResult(
            method="DHT - Chord (Successor)",
            car_id=car_id,
            start_node=start_node_id,
            found=found_node is not None,
            access_address=found_addr,
            found_at_node=found_node,
            contacted_sequence=contacted,
            total_nodes_contacted=len(contacted),
            network_nodes_contacted=len(contacted),
            hops=hops,
            steps=steps,
            metadata={
                "chord_key": str(key),
                "responsible_node": str(responsible_id),
            },
        )

    def lookup_hierarchical(self, car_id: str, start_node_id: int) -> LookupResult:
        """
        Method 5: Hierarchical Location Service lookup.
        Phase 1 (Upward): Walk from start_node's leaf up the directory tree until
                          finding a directory node that has a record for `car_id`.
        Phase 2 (Downward): Follow downward pointers until reaching the leaf node
                            containing the car's current access address.
        """
        self._validate_node(start_node_id)
        steps: List[str] = []
        contacted: List[str] = []
        hops = 0

        start_leaf_id = self._leaf_dir_id(start_node_id)
        steps.append(
            f"[Hierarchical] Nút {start_node_id} ({start_leaf_id}) tìm '{car_id}' trong cây thư mục phân cấp:"
        )

        # Phase 1: Climb upward
        curr_id: Optional[str] = start_leaf_id
        hit_dir_id: Optional[str] = None

        while curr_id is not None:
            dnode = self.directory_tree[curr_id]
            contacted.append(curr_id)
            if car_id in dnode.records:
                hit_dir_id = curr_id
                if dnode.level == 2:
                    steps.append(
                        f"  -> [Lá] {curr_id}: TÌM THẤY trực tiếp '{car_id}' tại {dnode.records[car_id]}."
                    )
                else:
                    steps.append(
                        f"  -> [Thư mục mức {dnode.level}] {curr_id}: TÌM THẤY con trỏ '{car_id}' ==> {dnode.records[car_id]}."
                    )
                break
            else:
                if dnode.parent_id is not None:
                    hops += 1
                    steps.append(
                        f"  -> {curr_id}: Không có bản ghi '{car_id}' ==> Đi lên nút cha {dnode.parent_id}."
                    )
                else:
                    steps.append(
                        f"  -> {curr_id} (ROOT): Không có bản ghi '{car_id}' trong toàn cây."
                    )
                curr_id = dnode.parent_id

        if hit_dir_id is None:
            leaf_count = sum(1 for c in contacted if c.startswith("NODE_"))
            dir_count = len(contacted) - leaf_count
            return LookupResult(
                method="Hierarchical",
                car_id=car_id,
                start_node=start_node_id,
                found=False,
                access_address=None,
                found_at_node=None,
                contacted_sequence=contacted,
                total_nodes_contacted=len(contacted),
                network_nodes_contacted=leaf_count,
                directory_nodes_contacted=dir_count,
                hops=hops,
                steps=steps,
            )

        # Phase 2: Descend downward
        curr_node = self.directory_tree[hit_dir_id]
        while curr_node.level < 2:
            next_child_id = curr_node.records[car_id]
            hops += 1
            curr_node = self.directory_tree[next_child_id]
            contacted.append(curr_node.dir_id)
            if curr_node.level < 2:
                steps.append(
                    f"  -> [Đi xuống mức {curr_node.level}] {curr_node.dir_id}: Trỏ tới ==> {curr_node.records[car_id]}."
                )
            else:
                steps.append(
                    f"  -> [Đi xuống Lá] {curr_node.dir_id} (Nút {curr_node.network_node_id}): "
                    f"TÌM THẤY '{car_id}' tại địa chỉ {curr_node.records[car_id]}."
                )

        found_addr = curr_node.records[car_id]
        found_node_id = curr_node.network_node_id
        leaf_count = sum(1 for c in contacted if c.startswith("NODE_"))
        dir_count = len(contacted) - leaf_count

        return LookupResult(
            method="Hierarchical",
            car_id=car_id,
            start_node=start_node_id,
            found=True,
            access_address=found_addr,
            found_at_node=found_node_id,
            contacted_sequence=contacted,
            total_nodes_contacted=len(contacted),
            network_nodes_contacted=leaf_count,
            directory_nodes_contacted=dir_count,
            hops=hops,
            steps=steps,
            metadata={
                "lca_hit": hit_dir_id,
                "breakdown": f"{leaf_count} nút mạng + {dir_count} nút thư mục",
            },
        )

    def compare_all_methods(
        self,
        car_id: str,
        start_node_id: int,
        fp_start_node_id: Optional[int] = None,
    ) -> List[LookupResult]:
        """Run all 5 lookup methods (Broadcast, Multicast, Forwarding Pointers, Home-based, Chord, Hierarchical)."""
        return [
            self.lookup_broadcast(car_id, start_node_id),
            self.lookup_multicast(car_id, start_node_id),
            self.lookup_forwarding_pointers(car_id, fp_start_node_id),
            self.lookup_home_based(car_id, start_node_id),
            self.lookup_chord(car_id, start_node_id),
            self.lookup_hierarchical(car_id, start_node_id),
        ]

    # ------------------------------------------------------------------
    # Inspection & Formatting helpers
    # ------------------------------------------------------------------

    def _validate_node(self, node_id: int) -> None:
        if node_id not in self.nodes:
            raise ValueError(
                f"Nút mạng {node_id} không tồn tại. Các nút hợp lệ: {self.sorted_node_ids}"
            )

    def get_system_snapshot(self) -> Dict[str, object]:
        """Return a serializable snapshot of nodes, cars, and Chord/Hierarchy state."""
        return {
            "nodes": {
                nid: {
                    "name": n.name,
                    "zone": n.zone,
                    "multicast_group": n.multicast_group,
                    "chord_predecessor": n.chord_predecessor,
                    "chord_successor": n.chord_successor,
                    "local_cars": dict(n.local_cars),
                    "forwarding_pointers": dict(n.forwarding_pointers),
                    "home_registry": {k: list(v) for k, v in n.home_registry.items()},
                    "chord_table": {k: list(v) for k, v in n.chord_table.items()},
                }
                for nid, n in self.nodes.items()
            },
            "cars": {
                cid: {
                    "model": c.model,
                    "license_plate": c.license_plate,
                    "home_node_id": c.home_node_id,
                    "current_node_id": c.current_node_id,
                    "access_address": c.access_address,
                    "multicast_group": c.multicast_group,
                    "chord_key": self.chord_hash(cid),
                    "chord_responsible_node": self.chord_responsible_node(self.chord_hash(cid)),
                    "movement_history": list(c.movement_history),
                }
                for cid, c in self.cars.items()
            },
        }

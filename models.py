"""
Data models for Lab 04: Distributed Systems - Naming (Định danh).
Models connected cars, network nodes (3, 9, 17, 25), hierarchical directory nodes,
and structured lookup results for comparing search methods.
"""

from typing import Dict, List, Optional


class Car:
    """Represents a connected car with a unique identifier and dynamic access address."""

    __slots__ = (
        "car_id",
        "model",
        "license_plate",
        "home_node_id",
        "current_node_id",
        "access_address",
        "multicast_group",
        "movement_history",
    )

    def __init__(
        self,
        car_id: str,
        model: str,
        license_plate: str,
        home_node_id: int,
        current_node_id: int,
        access_address: str,
        multicast_group: str,
        movement_history: Optional[List[int]] = None,
    ) -> None:
        self.car_id = car_id
        self.model = model
        self.license_plate = license_plate
        self.home_node_id = home_node_id
        self.current_node_id = current_node_id
        self.access_address = access_address
        self.multicast_group = multicast_group
        self.movement_history = (
            list(movement_history) if movement_history else [current_node_id]
        )

    def __repr__(self) -> str:
        return (
            f"Car(car_id={self.car_id!r}, current_node_id={self.current_node_id}, "
            f"access_address={self.access_address!r})"
        )


class NetworkNode:
    """Represents a network node (IDs: 3, 9, 17, 25) in the distributed system."""

    __slots__ = (
        "node_id",
        "name",
        "zone",
        "multicast_group",
        "local_cars",
        "forwarding_pointers",
        "home_registry",
        "chord_table",
        "chord_successor",
        "chord_predecessor",
    )

    def __init__(
        self,
        node_id: int,
        name: str,
        zone: str,
        multicast_group: str,
    ) -> None:
        self.node_id = node_id
        self.name = name
        self.zone = zone
        self.multicast_group = multicast_group
        # Cars currently physically attached to this node: {car_id: access_address}
        self.local_cars: Dict[str, str] = {}
        # Forwarding pointers left when a car migrates away: {car_id: next_node_id}
        self.forwarding_pointers: Dict[str, int] = {}
        # Home-based location registry: {car_id: (current_node_id, access_address)}
        self.home_registry: Dict[str, tuple] = {}
        # Chord DHT storage: {car_id: (key, current_node_id, access_address)}
        self.chord_table: Dict[str, tuple] = {}
        # Chord ring links (successor-based, no finger table required)
        self.chord_successor: Optional[int] = None
        self.chord_predecessor: Optional[int] = None

    def __repr__(self) -> str:
        return f"NetworkNode(node_id={self.node_id}, name={self.name!r})"


class DirectoryNode:
    """Represents a node in the Hierarchical Location Service tree."""

    __slots__ = (
        "dir_id",
        "level",
        "parent_id",
        "children_ids",
        "network_node_id",
        "records",
    )

    def __init__(
        self,
        dir_id: str,
        level: int,
        parent_id: Optional[str] = None,
        children_ids: Optional[List[str]] = None,
        network_node_id: Optional[int] = None,
    ) -> None:
        self.dir_id = dir_id
        self.level = level  # 0 = Root, 1 = Zone Directory, 2 = Leaf (Network Node)
        self.parent_id = parent_id
        self.children_ids: List[str] = list(children_ids) if children_ids else []
        self.network_node_id = network_node_id
        # Internal nodes: {car_id: child_dir_id}; Leaf nodes: {car_id: access_address}
        self.records: Dict[str, str] = {}

    def __repr__(self) -> str:
        return f"DirectoryNode(dir_id={self.dir_id!r}, level={self.level})"


class LookupResult:
    """Structured result of searching for a car using one of the 5 naming methods."""

    __slots__ = (
        "method",
        "car_id",
        "start_node",
        "found",
        "access_address",
        "found_at_node",
        "contacted_sequence",
        "total_nodes_contacted",
        "network_nodes_contacted",
        "directory_nodes_contacted",
        "hops",
        "steps",
        "metadata",
    )

    def __init__(
        self,
        method: str,
        car_id: str,
        start_node: int,
        found: bool,
        access_address: Optional[str],
        found_at_node: Optional[int],
        contacted_sequence: List[str],
        total_nodes_contacted: int,
        network_nodes_contacted: int,
        directory_nodes_contacted: int = 0,
        hops: int = 0,
        steps: Optional[List[str]] = None,
        metadata: Optional[Dict[str, str]] = None,
    ) -> None:
        self.method = method
        self.car_id = car_id
        self.start_node = start_node
        self.found = found
        self.access_address = access_address
        self.found_at_node = found_at_node
        self.contacted_sequence = contacted_sequence
        self.total_nodes_contacted = total_nodes_contacted
        self.network_nodes_contacted = network_nodes_contacted
        self.directory_nodes_contacted = directory_nodes_contacted
        self.hops = hops
        self.steps: List[str] = steps if steps is not None else []
        self.metadata: Dict[str, str] = metadata if metadata is not None else {}

    def __repr__(self) -> str:
        return (
            f"LookupResult(method={self.method!r}, found={self.found}, "
            f"total_nodes_contacted={self.total_nodes_contacted})"
        )

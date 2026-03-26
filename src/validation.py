"""Workflow validation: cycle detection, structure validation, DAG construction."""

from collections import defaultdict

from src.models import WorkflowDAG, WorkflowNode


class ValidationError(Exception):
    """Raised when workflow validation fails."""

    pass


def validate_and_build_dag(dag: WorkflowDAG) -> dict[str, set[str]]:
    """
    Validate workflow and return adjacency list for DAG traversal.

    Validates:
    1. All dependency references exist
    2. No circular dependencies
    3. At least one node with no dependencies (entry point)

    Returns:
        adjacency_list: node_id -> set of child node ids (reverse of dependencies)
    """
    node_ids = {node.id for node in dag.nodes}
    if not node_ids:
        raise ValidationError("Workflow must have at least one node")

    # Build adjacency: node -> its dependencies (parents)
    parents: dict[str, set[str]] = defaultdict(set)
    children: dict[str, set[str]] = defaultdict(set)

    for node in dag.nodes:
        for dep in node.dependencies:
            if dep not in node_ids:
                raise ValidationError(f"Node '{node.id}' references non-existent dependency '{dep}'")
            parents[node.id].add(dep)
            children[dep].add(node.id)

    # Cycle detection using DFS
    if _has_cycle(dag.nodes, parents):
        raise ValidationError("Workflow contains circular dependencies")

    # Ensure at least one entry point
    entry_points = [n.id for n in dag.nodes if not n.dependencies]
    if not entry_points:
        raise ValidationError("Workflow must have at least one node with no dependencies")

    return dict(children)


def _has_cycle(nodes: list[WorkflowNode], parents: dict[str, set[str]]) -> bool:
    """Detect cycles using DFS with recursion stack."""
    visited: set[str] = set()
    rec_stack: set[str] = set()

    def visit(node_id: str) -> bool:
        visited.add(node_id)
        rec_stack.add(node_id)

        for dep in parents.get(node_id, set()):
            if dep not in visited:
                if visit(dep):
                    return True
            elif dep in rec_stack:
                return True

        rec_stack.remove(node_id)
        return False

    for node in nodes:
        if node.id not in visited:
            if visit(node.id):
                return True
    return False


def get_node_by_id(dag: WorkflowDAG, node_id: str) -> WorkflowNode | None:
    """Get node by id from DAG."""
    for node in dag.nodes:
        if node.id == node_id:
            return node
    return None

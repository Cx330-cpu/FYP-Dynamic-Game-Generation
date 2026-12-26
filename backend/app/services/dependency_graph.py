"""Build the RQ1 content graph from the shared validator's reference catalogue."""

from app.contracts.coordination import ContentDependencyGraph, DependencyEdge, DependencyNode
from app.services.references import DOMAINS, extract_references


def _components(adjacency):
    """Iterative Kosaraju traversal. Report cyclic components without enumerating cycles."""
    visited, finished = set(), []
    reverse = {node: set() for node in adjacency}
    for source, targets in adjacency.items():
        for target in targets:
            reverse[target].add(source)
    for root in adjacency:
        if root in visited:
            continue
        visited.add(root)
        stack = [(root, iter(sorted(adjacency[root])))]
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                finished.append(node)
                stack.pop()
            elif child not in visited:
                visited.add(child)
                stack.append((child, iter(sorted(adjacency[child]))))
    visited.clear()
    groups = []
    for root in reversed(finished):
        if root in visited:
            continue
        visited.add(root)
        stack, group = [root], []
        while stack:
            node = stack.pop()
            group.append(node)
            children = reverse[node] - visited
            visited.update(children)
            stack.extend(children)
        if len(group) > 1 or root in adjacency[root]:
            groups.append(sorted(group))
    return sorted(groups)


def extract_dependency_graph(snapshot):
    definitions = snapshot["content_definitions"]
    nodes = [DependencyNode(entity_id=entity_id, domain=domain, status=entity.get("status", "active"))
             for domain in DOMAINS for entity_id, entity in sorted(definitions[domain].items())]
    adjacency = {node.entity_id: set() for node in nodes}
    edges = []
    for ref in sorted(extract_references(snapshot), key=lambda item: item.field_path):
        if ref.source_domain not in DOMAINS or ref.target_domain not in DOMAINS:
            continue  # History/runtime and local targets remain in the full WorldContext.
        if ref.source_id not in definitions[ref.source_domain] or ref.target_id not in definitions[ref.target_domain]:
            continue
        prerequisite = (ref.kind == "condition" or "prerequisite_quest_ids" in ref.field_path
                        or ref.field_path.endswith(".lock_item_id"))
        kind = "functional_prereq" if prerequisite else "content_explicit"
        edges.append(DependencyEdge(src=ref.source_id, dst=ref.target_id, edge_type=ref.kind,
                                    dependency_kind=kind, change_sensitivity=kind if prerequisite else "structural_ref",
                                    evidence=ref.field_path))
        adjacency[ref.source_id].add(ref.target_id)
    return ContentDependencyGraph(world_version=snapshot["world_version"], world_state_hash=snapshot["state_hash"],
                                  nodes=nodes, edges=edges, legal_cycles_detected=_components(adjacency))

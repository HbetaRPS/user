
import json
from pathlib import Path

MAX_CHARS = 30_000

KEYWORDS = {
    "composer": 12,
    "prosemirror": 12,
    "send": 12,
    "stop": 12,
    "response complete": 15,
    "statusbar": 12,
    "busy": 12,
    "generating": 12,
    "assistant": 10,
    "you said": 12,
    "message": 8,
    "textbox": 10,
    "edit": 5,
    "button": 5,
    "invoke": 8,
    "legacyiaccessible": 8,
    "value": 3,
    "text": 3,
    "document": 5,
    "title": 5,
    "chatgpt": 3,
}

IMPORTANT_FIELDS = {
    "index", "node_index", "parent", "parent_index",
    "name", "type", "control_type", "class_name",
    "automation_id", "value", "text", "title",
    "is_enabled", "is_offscreen", "is_keyboard_focusable",
    "is_password", "is_control_element", "is_content_element",
    "patterns", "legacy", "runtime_id", "rect",
    "children", "depth", "hwnd", "pid"
}


def compact(value, limit=450):
    try:
        result = json.dumps(
            value, ensure_ascii=False, separators=(",", ":")
        )
    except Exception:
        result = str(value)

    return result if len(result) <= limit else result[:limit] + "..."


def score_node(node):
    content = json.dumps(node, ensure_ascii=False).lower()
    score = sum(
        weight for word, weight in KEYWORDS.items()
        if word in content
    )

    if isinstance(node, dict):
        for key in node:
            if key.lower() in ("patterns", "automation_id"):
                score += 3

    return score


def find_node_arrays(obj, path="$"):
    found = []

    if isinstance(obj, dict):
        for key, value in obj.items():
            child_path = f"{path}.{key}"

            if (
                isinstance(value, list)
                and value
                and all(isinstance(x, dict) for x in value)
            ):
                if any(
                    k in value[0]
                    for k in ("name", "control_type", "class_name",
                              "automation_id", "parent_index")
                ):
                    found.append((child_path, value))

            found.extend(find_node_arrays(value, child_path))

    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            found.extend(find_node_arrays(value, f"{path}[{i}]"))

    return found


def select_fields(node):
    if not isinstance(node, dict):
        return node

    selected = {}

    for key, value in node.items():
        if key.lower() in IMPORTANT_FIELDS:
            selected[key] = value

        elif key.lower() in ("properties", "patterns", "legacy"):
            selected[key] = value

    if not selected:
        selected = {
            str(k): v for k, v in list(node.items())[:12]
        }

    return selected


def build_report(source):
    data = json.loads(source.read_text(encoding="utf-8"))

    lines = [
        "=" * 60,
        "GASPAR DISCOVERY - REDUCED REPORT",
        f"SOURCE: {source}",
        "=" * 60,
        "\n[GLOBAL METADATA]"
    ]

    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, (dict, list)):
                if key.lower() in (
                    "processes", "windows", "metadata",
                    "candidates", "summary"
                ):
                    lines.append(f"{key}: {compact(value, 1800)}")
            else:
                lines.append(f"{key}: {compact(value, 300)}")

    arrays = find_node_arrays(data)

    candidates = []

    for array_path, nodes in arrays:
        for position, node in enumerate(nodes):
            score = score_node(node)

            if score >= 5:
                candidates.append({
                    "score": score,
                    "array": array_path,
                    "position": position,
                    "node": node
                })

    candidates.sort(
        key=lambda x: x["score"],
        reverse=True
    )

    lines.append("\n[RELEVANT UIA NODES]")
    lines.append(f"TOTAL MATCHES: {len(candidates)}")

    for item in candidates:
        node = select_fields(item["node"])

        block = (
            f"\nSCORE: {item['score']}\n"
            f"ARRAY: {item['array']}\n"
            f"POSITION: {item['position']}\n"
            f"NODE: {compact(node, 1200)}\n"
        )

        lines.append(block)

    report = "\n".join(lines)
    report = report[:MAX_CHARS]

    return report, len(candidates)


def main():
    folders = [
        "gaspar_discovery_generando",
        "gaspar_discovery_terminado"
    ]

    for folder in folders:
        source = Path(folder) / "discovery_report.json"

        if not source.exists():
            print(f"PENDING: {source}")
            continue

        try:
            report, matches = build_report(source)

            destination = (
                Path(folder) / "discovery_reduced.txt"
            )

            destination.write_text(
                report,
                encoding="utf-8"
            )

            print(f"\nSOURCE: {source}")
            print(f"MATCHES: {matches}")
            print(f"CHARACTERS: {len(report)}")
            print(f"OUTPUT: {destination}")

        except Exception as error:
            print(f"ERROR: {source}: {error}")


if __name__ == "__main__":
    main()

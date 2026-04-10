"""Convert Claude conversations.json export to individual markdown files."""

import json
import os
import re
import sys
from datetime import datetime


def slugify(text: str, max_len: int = 60) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text[:max_len] or "untitled"


def format_timestamp(ts: str) -> str:
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    except Exception:
        return ts


def render_content(content_items: list) -> str:
    parts = []
    for item in content_items:
        if item.get("type") == "text":
            text = item.get("text", "").strip()
            if text:
                parts.append(text)
    return "\n\n".join(parts)


def conversation_to_markdown(conv: dict) -> str:
    name = conv.get("name", "").strip() or "Untitled conversation"
    summary = conv.get("summary", "").strip()
    created = format_timestamp(conv.get("created_at", ""))
    updated = format_timestamp(conv.get("updated_at", ""))
    uuid = conv.get("uuid", "")

    lines = [f"# {name}", ""]
    lines += [
        f"- **Created:** {created}",
        f"- **Updated:** {updated}",
        f"- **ID:** {uuid}",
    ]
    if summary:
        lines += ["", f"> {summary}"]
    lines += ["", "---", ""]

    for msg in conv.get("chat_messages", []):
        sender = msg.get("sender", "unknown")
        ts = format_timestamp(msg.get("created_at", ""))
        content_items = msg.get("content", [])

        # Fall back to top-level text if content is empty
        if not content_items:
            text = msg.get("text", "").strip()
            if text:
                content_items = [{"type": "text", "text": text}]

        body = render_content(content_items)
        if not body:
            continue

        if sender == "human":
            role_header = f"### Human  \n*{ts}*"
        else:
            role_header = f"### Assistant  \n*{ts}*"

        lines += [role_header, "", body, "", "---", ""]

    return "\n".join(lines)


def main():
    if len(sys.argv) < 2:
        # Try to find conversations.json automatically
        candidates = []
        for root, dirs, files in os.walk("."):
            for f in files:
                if f == "conversations.json":
                    candidates.append(os.path.join(root, f))
        if not candidates:
            print("Usage: python3 convert.py <conversations.json> [output_dir]")
            sys.exit(1)
        input_path = candidates[0]
        print(f"Found: {input_path}")
    else:
        input_path = sys.argv[1]

    output_dir = sys.argv[2] if len(sys.argv) > 2 else "output"
    os.makedirs(output_dir, exist_ok=True)

    with open(input_path, encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, dict):
        # Some exports wrap the list in a key
        data = data.get("conversations", list(data.values())[0])

    def has_content(conv: dict) -> bool:
        return any(
            any(c.get("text", "").strip() for c in msg.get("content", []))
            or msg.get("text", "").strip()
            for msg in conv.get("chat_messages", [])
        )

    before = len(data)
    data = [c for c in data if has_content(c)]
    print(f"Converting {len(data)}/{before} conversations (skipped {before - len(data)} empty) to {output_dir}/")

    used_names: dict[str, int] = {}
    for conv in data:
        name = conv.get("name", "").strip() or "untitled"
        date_prefix = conv.get("created_at", "")[:10]  # YYYY-MM-DD
        base = f"{date_prefix}-{slugify(name)}"

        # Deduplicate filenames
        count = used_names.get(base, 0)
        used_names[base] = count + 1
        filename = f"{base}-{count}.md" if count > 0 else f"{base}.md"

        md = conversation_to_markdown(conv)
        out_path = os.path.join(output_dir, filename)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(md)
        print(f"  {filename}")

    print("Done.")


if __name__ == "__main__":
    main()

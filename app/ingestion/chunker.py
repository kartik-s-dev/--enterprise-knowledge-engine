
from app.ingestion.loader import load_documents


DEFAULT_CHUNK_SIZE = 900
DEFAULT_OVERLAP_LINES = 2


def split_long_lines(lines, max_chars):
    result = []

    for line in lines:
        if len(line) <= max_chars:
            result.append(line)
            continue

        for start in range(0, len(line), max_chars):
            result.append(line[start:start + max_chars])

    return result


def is_table_separator(line):
    if not line.strip().startswith("|"):
        return False

    cells = line.strip().strip("|").split("|")

    return bool(cells) and all(
        cell.strip().replace(":", "").replace("-", "") == ""
        and "-" in cell
        for cell in cells
    )


def is_table_start(lines, index):
    return (
        index + 1 < len(lines)
        and lines[index].strip().startswith("|")
        and is_table_separator(lines[index + 1])
    )


def pack_normal_lines(lines, max_chars, overlap_lines):
    lines = split_long_lines(lines, max_chars)

    chunks = []
    current_lines = []

    for line in lines:
        candidate = current_lines + [line]

        if len("\n".join(candidate)) <= max_chars:
            current_lines = candidate
            continue

        if current_lines:
            chunks.append("\n".join(current_lines).strip())

            overlap = (
                current_lines[-overlap_lines:]
                if overlap_lines
                else []
            )

            while overlap and len("\n".join(overlap + [line])) > max_chars:
                overlap.pop(0)

            current_lines = overlap + [line]
        else:
            current_lines = [line]

    if current_lines:
        content = "\n".join(current_lines).strip()

        if content:
            chunks.append(content)

    return chunks


def pack_table_rows(prefix, rows, max_chars):
    prefix_text = "\n".join(prefix)

    if len(prefix_text) > max_chars:
        raise ValueError(
            "Markdown table heading and headers exceed chunk size limit"
        )

    chunks = []
    current_rows = []

    for row in rows:
        candidate_rows = current_rows + [row]
        candidate_text = prefix_text + "\n" + "\n".join(candidate_rows)

        if len(candidate_text) <= max_chars:
            current_rows = candidate_rows
            continue

        if current_rows:
            chunks.append(
                prefix_text + "\n" + "\n".join(current_rows)
            )

        current_rows = [row]

        single_row_text = prefix_text + "\n" + row

        if len(single_row_text) > max_chars:
            raise ValueError(
                "Markdown table row cannot fit within chunk size limit"
            )

    if current_rows:
        chunks.append(
            prefix_text + "\n" + "\n".join(current_rows)
        )

    return chunks


def chunk_document(
    document,
    max_chars=DEFAULT_CHUNK_SIZE,
    overlap_lines=DEFAULT_OVERLAP_LINES,
):
    if max_chars <= 0:
        raise ValueError("max_chars must be greater than zero")

    if overlap_lines < 0:
        raise ValueError("overlap_lines cannot be negative")

    lines = document["content"].splitlines()

    chunks = []
    pending_lines = []
    index = 0

    while index < len(lines):

        if not is_table_start(lines, index):
            pending_lines.append(lines[index])
            index += 1
            continue

        # Identify the heading immediately associated with this table.
        heading = None

        for position in range(len(pending_lines) - 1, -1, -1):
            candidate = pending_lines[position].strip()

            if candidate.startswith("#"):
                between_lines = pending_lines[position + 1:]

                if all(not line.strip() for line in between_lines):
                    heading = candidate
                    pending_lines = pending_lines[:position]
                break

            if candidate:
                break

        # Finish normal text before processing the table.
        chunks.extend(
            pack_normal_lines(
                pending_lines,
                max_chars,
                overlap_lines,
            )
        )
        pending_lines = []

        header = lines[index]
        separator = lines[index + 1]

        table_rows = []
        index += 2

        while index < len(lines) and lines[index].strip().startswith("|"):
            table_rows.append(lines[index])
            index += 1

        prefix = []

        if heading:
            prefix.append(heading)

        prefix.extend([header, separator])

        chunks.extend(
            pack_table_rows(prefix, table_rows, max_chars)
        )

    # Process remaining normal text.
    chunks.extend(
        pack_normal_lines(
            pending_lines,
            max_chars,
            overlap_lines,
        )
    )

    result = []

    for chunk_index, content in enumerate(chunks, start=1):
        content = content.strip()

        if not content:
            continue

        if len(content) > max_chars:
            raise ValueError(
                f"Generated chunk exceeds size limit: "
                f"{document['document_id']} chunk {chunk_index}"
            )

        result.append({
            "chunk_id": (
                f"{document['document_id']}::chunk_{chunk_index:04d}"
            ),
            "document_id": document["document_id"],
            "title": document["title"],
            "document_type": document["document_type"],
            "service_id": document["service_id"],
            "team_id": document["team_id"],
            "access_level": document["access_level"],
            "version": document["version"],
            "source_path": document["source_path"],
            "content": content,
        })

    return result


def chunk_documents(documents):
    all_chunks = []

    for document in documents:
        all_chunks.extend(chunk_document(document))

    return all_chunks


if __name__ == "__main__":
    documents = load_documents()
    chunks = chunk_documents(documents)

    oversized = [
        chunk for chunk in chunks
        if len(chunk["content"]) > DEFAULT_CHUNK_SIZE
    ]

    print("DOCUMENT CHUNKING")
    print(f"Documents processed: {len(documents)}")
    print(f"Total chunks created: {len(chunks)}")
    print(f"Oversized chunks: {len(oversized)}")

    if oversized:
        raise SystemExit("CHUNK VALIDATION FAILED")

    print("CHUNK VALIDATION PASSED")

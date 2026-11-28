"""CSV and PDF export for LedgerMatch results (standard library only)."""

from __future__ import annotations

import csv
from datetime import datetime
from io import StringIO
from typing import Iterable, List, Optional, Sequence, Tuple

Table = Tuple[str, Sequence[str], Sequence[Sequence[object]]]

PAGE_WIDTH = 842
PAGE_HEIGHT = 595
MARGIN_LEFT = 36
TOP_Y = 558
BOTTOM_Y = 48
FOOTER_Y = 24
LINE_HEIGHT = 13


def export_filename(ext: str, run_time: Optional[datetime] = None) -> str:
    ts = (run_time or datetime.now()).strftime("%Y%m%d-%H%M%S")
    return f"ledgermatch-results-{ts}.{ext}"


def export_csv(tables: Iterable[Table]) -> bytes:
    """Serialize result tables to UTF-8 CSV with title rows and blank separators."""
    buf = StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    first = True
    for title, headers, rows in tables:
        if not first:
            writer.writerow([])
        first = False
        writer.writerow([title])
        writer.writerow(list(headers))
        for row in rows:
            writer.writerow([str(v) for v in row])
    return buf.getvalue().encode("utf-8")


def _pdf_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
    )


def _ascii_safe(text: str) -> str:
    return text.encode("ascii", errors="replace").decode("ascii")


def _format_table_lines(
    headers: Sequence[str], rows: Sequence[Sequence[object]]
) -> Tuple[str, str, List[str]]:
    str_headers = [_ascii_safe(str(h)) for h in headers]
    str_rows = [[_ascii_safe(str(v)) for v in row] for row in rows]
    widths = [len(h) for h in str_headers]
    for row in str_rows:
        for idx, cell in enumerate(row):
            if idx < len(widths) and len(cell) > widths[idx]:
                widths[idx] = len(cell)

    def fmt_row(cells: Sequence[str]) -> str:
        padded = []
        for idx, cell in enumerate(cells):
            w = widths[idx] if idx < len(widths) else len(cell)
            padded.append(cell.ljust(w))
        return "  ".join(padded).rstrip()

    header_line = fmt_row(str_headers)
    sep_line = "  ".join("-" * w for w in widths)
    data_lines = [fmt_row(row) for row in str_rows]
    return header_line, sep_line, data_lines


def export_pdf(
    tables: Iterable[Table], run_time: Optional[datetime] = None
) -> bytes:
    """Generate a landscape A4 PDF document with repeated table headers and page footers."""
    now = run_time or datetime.now()
    heading = f"LedgerMatch Results  |  Run: {now.strftime('%Y-%m-%d %H:%M:%S')}"

    # Each page is a list of (y, font_name, font_size, text)
    pages: List[List[Tuple[int, str, int, str]]] = [[]]
    y = TOP_Y

    def add_line(text: str, *, bold: bool = False, size: int = 9) -> None:
        nonlocal y
        font = "F2" if bold else "F1"
        pages[-1].append((y, font, size, text))
        y -= LINE_HEIGHT

    def new_page() -> None:
        nonlocal y
        pages.append([])
        y = TOP_Y

    # Heading on first page
    add_line(heading, bold=True, size=12)
    y -= 6

    table_list = list(tables)
    for t_idx, (title, headers, rows) in enumerate(table_list):
        header_line, sep_line, data_lines = _format_table_lines(headers, rows)

        # Ensure room for title + header + separator + at least 1 line
        if y - (4 * LINE_HEIGHT) < BOTTOM_Y:
            new_page()

        add_line(_ascii_safe(title), bold=True, size=10)
        add_line(header_line, bold=True, size=9)
        add_line(sep_line, bold=False, size=9)

        if not data_lines:
            add_line("(No items to show.)", bold=False, size=9)
        else:
            for dline in data_lines:
                if y < BOTTOM_Y:
                    new_page()
                    add_line(f"{_ascii_safe(title)} (cont.)", bold=True, size=10)
                    add_line(header_line, bold=True, size=9)
                    add_line(sep_line, bold=False, size=9)
                add_line(dline, bold=False, size=9)

        if t_idx < len(table_list) - 1:
            y -= LINE_HEIGHT

    total_pages = len(pages)
    for p_idx, items in enumerate(pages, start=1):
        items.append((FOOTER_Y, "F1", 9, f"Page {p_idx} of {total_pages}"))

    # Assemble PDF objects
    objects: List[bytes] = []
    # 1: Catalog, 2: Pages, 3: Courier, 4: Courier-Bold
    page_obj_ids = [6 + 2 * i for i in range(total_pages)]
    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)

    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(
        f"<< /Type /Pages /Kids [{kids_str}] /Count {total_pages} >>".encode("ascii")
    )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold >>")

    for i, items in enumerate(pages):
        stream_lines = ["BT"]
        for ly, font, size, text in items:
            escaped = _pdf_escape(text)
            stream_lines.append(
                f"/{font} {size} Tf 1 0 0 1 {MARGIN_LEFT} {ly} Tm ({escaped}) Tj"
            )
        stream_lines.append("ET")
        stream_bytes = "\n".join(stream_lines).encode("latin-1", errors="replace")

        content_obj = (
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        content_id = 5 + 2 * i
        page_obj = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
            f"/Contents {content_id} 0 R >>"
        ).encode("ascii")
        objects.append(content_obj)
        objects.append(page_obj)

    out = bytearray(b"%PDF-1.4\n")
    offsets: List[int] = [0]
    for obj_num, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{obj_num} 0 obj\n".encode("ascii"))
        out.extend(body)
        out.extend(b"\nendobj\n")

    xref_offset = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    out.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(out)

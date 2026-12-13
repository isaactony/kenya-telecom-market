"""Pull every text table out of the Communications Authority's quarterly sector statistics reports.

Usage: python -I ingest/extract_tables.py data/raw/ca data/raw/ca_tables.csv

Each report is run through `pdftotext -layout`. A table starts at a caption line ("Table 2: Mobile Money
Transfer Service") outside the table of contents and ends at its "Source:" line, the next caption, a figure
caption, a numbered section heading or the next line of running prose. Inside a table, a line that ends in one or more numbers is a data row. Lines with words and no numbers
are kept too: the ones before the first data row become the header, and for every data row the text lines
directly above and below it are stored, because operator names often wrap ("Safaricom" / "30,135,142 ..." /
"Limited"). Deciding which wrapped fragment names the row is left to dbt.

Every value keeps the report, page, line and the character position where it ends. Its column number is
worked out against the table's widest row (see place_in_columns), because blank cells are simply missing from
the text. Nothing else is interpreted here: what each column means is set per report in dbt.
"""
import csv
import re
import subprocess
import sys
from pathlib import Path

CAPTION = re.compile(r"^\s*Table\s*(\d+)\s*[:.\-]\s*(.+?)\s*$")
TOC_LINE = re.compile(r"\.{4,}|\s\d+\s*$")
STOP = re.compile(r"^\s*(Source\s*:|,\s*Source|Figure\s*\d+|\d+(\.\d+)+\s+[A-Z])", re.I)
# A value: 1,234,567 or 12.5 or (3.4) or -12.5 or a lone dash (some tables use _ or an en dash) for zero or
# not applicable, optionally with % or a footnote mark (* or **). One table uses apostrophes as thousands
# separators (329'660).
VALUE = r"\(?-?\d[\d,']*(?:\.\d+)?\)?%?\*{0,2}|[-_\u2013\u2014]"
ROW = re.compile(rf"^(?P<label>.*?)(?P<values>(?:(?<=\s)|^)(?:{VALUE})(?:\s+(?:{VALUE}))*)\s*$")
# Newer reports open with an uncaptioned "Summary of ICT indicators" table. It starts at the first
# "Indicator/Period" header after that heading and runs over page breaks until the first numbered section.
SUMMARY_HEADING = re.compile(r"^\s*(SUMMARY OF (ICT |KEY |SECTOR )*INDICATORS|KEY (ICT |SECTOR )?INDICATORS)\s*$", re.I)
SUMMARY_START = re.compile(r"^\s*Indicator\s*/\s*Period\b", re.I)
SUMMARY_END = re.compile(r"^\s*(1\.\s+MOBILE|1\.1\s|LIST OF|Table\s*1\s*[:.])", re.I)
REPORT = re.compile(r"ca_(\d{4})-(\d{2})_Q([\d-]+)\.pdf")


def text_lines(pdf):
    out = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    page = 1
    for i, line in enumerate(out.split("\n"), start=1):
        for _ in range(line.count("\f")):
            page += 1
        yield page, i, line.replace("\f", "")


def is_prose(line):
    """A line of running text: nine or more words separated by single spaces. Table cells are separated by
    runs of spaces, so a line like this means the report's narrative has resumed and the table is over.
    (Tables run on across page breaks, so a page break alone does not end one.)"""
    text = line.strip()
    return len(re.findall(r"[A-Za-z]{2,}", text)) >= 9 and "  " not in text


def split_row(line):
    m = ROW.match(line)
    if not m:
        return None
    label = m.group("label").rstrip()
    # A header line that happens to end in a number ("Operator   Jul-Sep 18", "Sep-18  Jun-18") is not a row.
    if re.search(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b", label) and \
            all(len(v.group(0).strip("-")) <= 2 for v in re.finditer(VALUE, m.group("values"))):
        return None
    # Text before the numbers that has no letters at all (a stray page number, say) is not a label.
    if label.strip() and not re.search(r"[A-Za-z]", label):
        return None
    values = []
    for v in re.finditer(VALUE, m.group("values")):
        values.append((v.group(0), m.start("values") + v.end()))
    return label, values



BROKEN = re.compile(r"^\d[\d,]*,$|^\d{1,3}(,\d{3})*,\d{1,2}$")  # "31,285," or "1,757,860,544,5"
SMALL = re.compile(r"^\d{1,3}$")


def repair_wrapped_digits(items):
    """Join digits that a narrow cell pushed onto a later line back onto their number.

    In a few tables the last digits of a long number are printed a line or two below it ("31,285," then
    "208" underneath). A number that ends in a comma, or whose last group has fewer than three digits, is
    joined to the short number found below it within a few characters of the same right edge. The line
    the digits came from is then dropped, keeping any words on it as text. Lines that hold only one or two
    small numbers and were not used this way are footnote markers or page numbers, and are dropped too.
    """
    out = [dict(i) for i in items]

    def attempt(item, cont):
        spare, fixed = list(cont["values"]), []
        for v, end in item["values"]:
            near = sorted((abs(c[1] - end), c) for c in spare if abs(c[1] - end) <= 8) if BROKEN.match(v) else []
            if near:
                spare.remove(near[0][1])
                fixed.append((v + near[0][1][0], end))
            else:
                fixed.append((v, end))
        return len(cont["values"]) - len(spare), fixed

    for k, item in enumerate(out):
        if item["kind"] != "row" or not any(BROKEN.match(v) for v, _ in item["values"]):
            continue
        # Of the next few lines of small numbers, use the one that completes the most broken numbers, so a
        # page number in between is not mistaken for the missing digits.
        options = []
        for j in range(k + 1, min(k + 5, len(out))):
            cont = out[j]
            if cont["kind"] == "row" and not cont.get("used") and all(SMALL.match(v) for v, _ in cont["values"]):
                used, fixed = attempt(item, cont)
                if used:
                    options.append((used, -j, j, fixed))
        if options:
            _, _, j, fixed = max(options)
            item["values"] = fixed
            out[j]["used"] = True
            if out[j]["label"]:
                out[j] = {"kind": "text", "text": out[j]["label"]}
    cleaned = []
    for i in out:
        if i["kind"] == "row" and (i.get("used") and not i["label"]):
            continue
        if i["kind"] == "row" and not i["label"] and len(i["values"]) <= 2 and all(re.fullmatch(r"\d{1,2}", v) for v, _ in i["values"]):
            continue  # a footnote marker or page number on its own line
        cleaned.append(i)
    return cleaned


def place_in_columns(values, edges):
    """Column number (1-based) for each value, given the right edges of the table's widest row.

    A row with as many values as the widest row maps one to one. A shorter row (a blank cell, a wrapped
    line) is fitted to the columns in order, choosing the placement with the smallest total distance between
    each value's right edge and its column's, so values never swap or share a column.
    """
    n, m = len(values), len(edges)
    if n >= m:
        return list(range(1, n + 1))
    ends = [e for _, e in values]
    inf = float("inf")
    # best[i][j]: cost of placing the first i values using the first j columns
    best = [[inf] * (m + 1) for _ in range(n + 1)]
    take = [[False] * (m + 1) for _ in range(n + 1)]
    for j in range(m + 1):
        best[0][j] = 0
    for i in range(1, n + 1):
        for j in range(i, m + 1):
            skip = best[i][j - 1]
            use = best[i - 1][j - 1] + abs(ends[i - 1] - edges[j - 1])
            best[i][j], take[i][j] = (use, True) if use <= skip else (skip, False)
    cols, i, j = [], n, m
    while i > 0:
        if take[i][j]:
            cols.append(j); i -= 1
        j -= 1
    return cols[::-1]


def extract(pdf):
    """Return one dict per data row, with the text lines found above and below it inside the same table."""
    tables, table, summary_state = [], None, "before"
    for page, line_no, line in text_lines(pdf):
        if summary_state == "before" and SUMMARY_HEADING.match(line):
            summary_state = "heading"
        elif summary_state == "heading" and table is None and SUMMARY_START.match(line):
            summary_state = "inside"
            table = {"table_no": 0, "caption": "Summary of ICT indicators", "page": page, "items": [],
                     "summary": True}
            tables.append(table)
            table["items"].append({"kind": "text", "text": re.sub(r"\s{2,}", " | ", line.strip())})
            continue
        if summary_state == "inside":
            if SUMMARY_END.match(line):
                summary_state, table = "done", None
            elif line.strip() and not re.match(r"^\s*[ivx]+\s*\|\s*P\s*a\s*g\s*e", line):
                parsed = split_row(line)
                if parsed and parsed[1]:
                    table["items"].append({"kind": "row", "page": page, "line": line_no,
                                           "label": re.sub(r"\s+", " ", parsed[0]).strip(), "values": parsed[1]})
                elif re.search(r"[A-Za-z]{2,}", line):
                    table["items"].append({"kind": "text", "text": re.sub(r"\s{2,}", " | ", line.strip())})
                continue
            else:
                continue
        cap = CAPTION.match(line)
        if cap and not TOC_LINE.search(line):
            table = {"table_no": int(cap.group(1)), "caption": cap.group(2), "page": page, "items": []}
            tables.append(table)
            continue
        if table is None:
            continue
        if STOP.match(line) or is_prose(line):
            table = None
            continue
        if not line.strip():
            continue
        parsed = split_row(line)
        if parsed and parsed[1]:
            label, values = parsed
            table["items"].append({"kind": "row", "page": page, "line": line_no,
                                   "label": re.sub(r"\s+", " ", label).strip(), "values": values})
        elif re.search(r"[A-Za-z]{2,}", line):
            table["items"].append({"kind": "text", "text": re.sub(r"\s{2,}", " | ", line.strip())})

    rows = []
    for t in tables:
        items = repair_wrapped_digits(t["items"])
        data = [i for i in items if i["kind"] == "row"]
        widest = max(data, key=lambda i: (len(i["values"]), i["line"]), default=None)
        edges = [e for _, e in widest["values"]] if widest else []
        for i in data:
            i["columns"] = place_in_columns(i["values"], edges)
        first = next((k for k, i in enumerate(items) if i["kind"] == "row"), None)
        header = [i["text"] for i in items[:first]] if first is not None else []
        for k, item in enumerate(items):
            if item["kind"] != "row":
                continue
            above, j = [], k - 1
            while j >= 0 and items[j]["kind"] == "text" and len(above) < 3:
                above.insert(0, items[j]["text"]); j -= 1
            below, j = [], k + 1
            while j < len(items) and items[j]["kind"] == "text" and len(below) < 3:
                below.append(items[j]["text"]); j += 1
            rows.append({**item, "table_no": t["table_no"], "caption": t["caption"], "caption_page": t["page"],
                         "header": " / ".join(header), "above": " / ".join(above), "below": " / ".join(below)})
    return rows


def main(src, out):
    files = sorted(Path(src).glob("ca_*.pdf"))
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["report", "fiscal_year", "fiscal_quarter", "table_no", "caption", "caption_page", "header",
                    "page", "line", "label", "above", "below", "values", "value_ends", "columns"])
        n = 0
        for pdf in files:
            m = REPORT.match(pdf.name)
            fy, q = f"{m.group(1)}/{m.group(2)}", m.group(3)
            for r in extract(pdf):
                w.writerow([pdf.name, fy, q, r["table_no"], r["caption"], r["caption_page"], r["header"],
                            r["page"], r["line"], r["label"], r["above"], r["below"],
                            "|".join(v for v, _ in r["values"]),
                            "|".join(str(e) for _, e in r["values"]), "|".join(map(str, r["columns"]))])
                n += 1
        print(f"{n} rows from {len(files)} reports")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

"""Read the numbers printed on the charts in the Communications Authority reports.

Usage: python -I ingest/extract_figures.py data/raw/ca data/raw/ca_figure_ocr.csv [first_report]

From mid 2022 the Authority stopped putting mobile subscriptions per operator and mobile money by provider in
text tables. The same numbers are still printed as data labels on the charts, so every chart image in the
mobile section is pulled out with pdfimages and read with Apple's Vision text recogniser (build/ocr, compiled
from ingest/ocr.swift). Small labels and labels printed sideways are easy to miss, so each image is also read
enlarged to twice its size and turned a quarter turn each way. Every text box is written out with the variant
it came from and its position, and dbt checks each value transcribed from a chart against this text.

Only reports from `first_report` onwards are read (default ca_2021-22_Q4.pdf, the first report whose mobile
money figures by provider are no longer in a text table).
"""
import csv
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

OCR = Path(__file__).resolve().parent.parent / "build" / "ocr"
MIN_W, MIN_H = 300, 200  # logos, page ornaments and masks are smaller than any chart
# (name, sips arguments). Positions in the output are relative to the variant that was read.
VARIANTS = [("original", []), ("enlarged", ["-z", "{h}", "{w}"]), ("turned_right", ["-r", "90"]),
            ("turned_left", ["-r", "270"])]


def images_on_pages(pdf, first, last, out_dir):
    listing = subprocess.run(["pdfimages", "-list", "-f", str(first), "-l", str(last), str(pdf)],
                             capture_output=True, text=True, check=True).stdout.splitlines()[2:]
    keep = set()
    for line in listing:
        parts = line.split()
        page, num, kind, w, h = int(parts[0]), int(parts[1]), parts[2], int(parts[3]), int(parts[4])
        if kind == "image" and w >= MIN_W and h >= MIN_H:
            keep.add((page, num))
    subprocess.run(["pdfimages", "-png", "-p", "-f", str(first), "-l", str(last), str(pdf), str(out_dir / "img")],
                   check=True)
    for png in sorted(out_dir.glob("img-*.png")):
        page, num = (int(x) for x in re.match(r"img-(\d+)-(\d+)\.png", png.name).groups())
        if (page, num) in keep:
            yield page, num, png


def main(src, out, first_report="ca_2021-22_Q4.pdf"):
    pdfs = [p for p in sorted(Path(src).glob("ca_*.pdf")) if p.name >= first_report]
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["report", "page", "image_no", "variant", "image_w", "image_h", "text", "confidence", "x", "y",
                    "w", "h"])
        for pdf in pdfs:
            pages = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pdf)], capture_output=True,
                                                                    text=True).stdout).group(1))
            with tempfile.TemporaryDirectory() as tmp:
                found = list(images_on_pages(pdf, 1, pages, Path(tmp)))
                if not found:
                    continue
                meta, sizes, files = {}, {}, []
                for page, num, p in found:
                    info = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(p)],
                                          capture_output=True, text=True).stdout
                    iw, ih = (int(v) for v in re.findall(r"pixel\w+: (\d+)", info))
                    for variant, args in VARIANTS:
                        out_png = p if not args else p.with_name(f"{p.stem}-{variant}.png")
                        if args:
                            subprocess.run(["sips", *[a.format(w=2 * iw, h=2 * ih) for a in args], str(p),
                                            "--out", str(out_png)], capture_output=True, check=True)
                        meta[out_png.name] = (page, num, variant)
                        sizes[out_png.name] = (iw, ih)
                        files.append(str(out_png))
                ocr = subprocess.run([str(OCR)] + files, capture_output=True, text=True, check=True).stdout
                n = 0
                for line in ocr.splitlines():
                    box = json.loads(line)
                    page, num, variant = meta[box["file"]]
                    iw, ih = sizes[box["file"]]
                    w.writerow([pdf.name, page, num, variant, iw, ih, box["text"], round(box["confidence"], 2),
                                round(box["x"], 4), round(box["y"], 4), round(box["w"], 4), round(box["h"], 4)])
                    n += 1
                print(f"{pdf.name}: {len(found)} charts, {n} text boxes", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])

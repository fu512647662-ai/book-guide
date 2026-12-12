"""Prepare bounded, ordered reading files with locations in the source edition."""

import argparse
import codecs
import hashlib
import json
import posixpath
from pathlib import Path
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile


def local_ref(base, href):
    ref = urlsplit(href)
    member = posixpath.join(posixpath.dirname(base), unquote(ref.path)) if ref.path else base
    return posixpath.normpath(member), unquote(ref.fragment)


def epub_units(source, book):
    from lxml import etree

    xml_parser = etree.XMLParser(resolve_entities=False, no_network=True, remove_comments=True)

    with ZipFile(source) as archive:
        def xml(member):
            return etree.fromstring(archive.read(member), parser=xml_parser)

        container = xml("META-INF/container.xml")
        opf = container.find(".//{*}rootfile").get("full-path")
        package = xml(opf)
        metadata = package.find("{*}metadata")
        if metadata is not None:
            book["title"] = metadata.findtext("{*}title") or source.stem
            book["authors"] = [el.text for el in metadata.findall("{*}creator") if el.text]
        manifest = {el.get("id"): el for el in package.findall("{*}manifest/{*}item")}
        spine = package.find("{*}spine")
        if spine is None or not spine.findall("{*}itemref"):
            raise ValueError("EPUB is missing its reading order (spine).")
        contents = []
        nav = next((el for el in manifest.values() if "nav" in el.get("properties", "").split()), None)
        if nav is not None:
            nav_file, _ = local_ref(opf, nav.get("href"))
            for node in xml(nav_file).iter("{*}nav"):
                nav_type = node.get("{http://www.idpf.org/2007/ops}type", "").split()
                if "toc" in nav_type or node.get("role") == "doc-toc":
                    contents.extend((a.get("href"), " ".join(a.itertext())) for a in node.iter("{*}a"))
        ncx = manifest.get(spine.get("toc"))
        if not contents and ncx is not None:
            nav_file, _ = local_ref(opf, ncx.get("href"))
            for point in xml(nav_file).iter("{*}navPoint"):
                target = point.find("{*}content")
                if target is not None:
                    contents.append((target.get("src"), point.findtext("{*}navLabel/{*}text") or ""))
        labels = {}
        for href, label in contents:
            if href and label.strip():
                member, fragment = local_ref(nav_file, href)
                title = " ".join(label.split())
                labels.setdefault(member, {})[fragment] = title
                book["toc"].append({"title": title, "location": member + ("#" + fragment if fragment else "")})

        for itemref in spine.iter("{*}itemref"):
            item_id = itemref.get("idref")
            item = manifest.get(item_id)
            if item is None:
                book["gaps"].append({"location": item_id, "reason": "阅读顺序指向缺失的清单项"})
                continue
            member, _ = local_ref(opf, item.get("href"))
            try:
                raw = archive.read(member)
            except KeyError:
                book["gaps"].append({"location": member, "reason": "书内缺少该阅读单元的文件"})
                continue
            media = item.get("media-type", "")
            if media not in {"application/xhtml+xml", "text/html", "application/xml", "image/svg+xml"}:
                yield member, member, "", [media or "non-text spine item"]
                continue
            try:
                root = etree.fromstring(raw, parser=xml_parser)
            except etree.XMLSyntaxError:
                # Some EPUB 2 files contain HTML entities that require the HTML parser.
                try:
                    raw.decode("utf-8-sig")
                    encoding = "utf-8"
                except UnicodeDecodeError:
                    encoding = None
                root = etree.fromstring(raw, parser=etree.HTMLParser(encoding=encoding, no_network=True))
            body = root.find(".//{*}body")
            yield from markup_units(body if body is not None else root, member, labels.get(member, {}))


def markup_units(body, member, labels):
    from lxml import etree

    blocks = {"p", "div", "li", "section", "article", "blockquote", "pre", "br", "hr", "tr", "dt", "dd"}
    headings = {"h1", "h2", "h3", "h4", "h5", "h6"}
    has_anchors = any(labels)
    title = labels.get("", posixpath.basename(member))
    location = member
    parts, visuals = [], []

    def unit():
        lines = (" ".join(line.split()) for line in "".join(parts).splitlines())
        return title, location, "\n".join(line for line in lines if line), visuals.copy()

    emitted = False
    walk = etree.iterwalk(body, events=("start", "end"))
    for event, el in walk:
        if not isinstance(el.tag, str):
            continue
        name = el.tag.rsplit("}", 1)[-1].rsplit(":", 1)[-1].lower()
        if event == "start":
            if name in {"head", "script", "style"}:
                walk.skip_subtree()
                continue
            anchor = el.get("id") or el.get("name")
            label = labels.get(anchor)
            if not has_anchors and name in {"h1", "h2", "h3"}:
                label = " ".join(" ".join(el.itertext()).split())
            if label:
                previous = unit()
                if previous[2] or previous[3]:
                    yield previous
                    emitted = True
                parts.clear()
                visuals.clear()
                title = label
                location = member + ("#" + anchor if anchor else "")
            if name in blocks or name in headings:
                parts.append("\n")
            if name in {"img", "image", "svg", "math", "object", "table"}:
                ref = el.get("src") or el.get("{http://www.w3.org/1999/xlink}href") or el.get("href") or el.get("data")
                visuals.append(name if not ref or ref.startswith("data:") else ref)
                alt = el.get("alt") or el.get("alttext")
                if alt:
                    parts.append(" [" + alt + "] ")
            parts.append(el.text or "")
        else:
            if name in blocks or name in headings:
                parts.append("\n")
            elif name in {"td", "th"}:
                parts.append(" | ")
            parts.append(el.tail or "")
    last = unit()
    if last[2] or last[3] or not emitted:
        yield last


def pdf_units(source, book):
    import pymupdf

    with pymupdf.open(source) as doc:
        if not doc.is_pdf:
            raise ValueError("The input file is not a PDF.")
        if doc.needs_pass:
            raise ValueError("PDF requires an unlocked copy or access through its reader.")
        book["title"] = doc.metadata.get("title") or source.stem
        book["toc"] = [{"title": title, "pdf_page": page} for _, title, page in doc.get_toc()]
        for number, page in enumerate(doc, 1):
            location = f"PDF 第 {number} 页"
            label = page.get_label()
            if label and label != str(number):
                location += f"（PDF 页标 {label}）"
            visuals = ["图像"] if page.get_image_info() else []
            if page.get_drawings():
                visuals.append("矢量图形")
            yield location, location, page.get_text("text", sort=True).strip(), visuals


def text_units(source, encoding):
    raw = source.read_bytes()
    if not encoding:
        utf16 = raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
        encoding = "utf-16" if utf16 else "utf-8-sig"
    lines = raw.decode(encoding).splitlines(keepends=True)
    for start in range(0, len(lines), 80):
        end = min(len(lines), start + 80)
        label = f"文本第 {start + 1}–{end} 行"
        yield label, label, "".join(lines[start:end]), []


def chunks(text, limit=5500):
    start = 0
    while start < len(text):
        end = min(start + limit, len(text))
        if end < len(text):
            cut = text.rfind("\n", start + limit // 2, end)
            if cut < 0:
                cut = max(text.rfind(mark, start + limit // 2, end) for mark in ("。", "！", "？", " "))
            if cut >= 0:
                end = cut + 1
        yield text[start:end]
        start = end


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("reading_dir", type=Path, help="New directory for text parts and index.json.")
    parser.add_argument("--encoding", help="Encoding for a plain-text or Markdown book.")
    args = parser.parse_args()
    source, dest = args.source, args.reading_dir
    fmt = source.suffix.lower()
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    book = {"source": source.name, "sha256": digest, "title": source.stem, "toc": [], "units": [], "gaps": []}
    if fmt == ".epub":
        units = epub_units(source, book)
    elif fmt == ".pdf":
        units = pdf_units(source, book)
    elif fmt in {".txt", ".md"}:
        units = text_units(source, args.encoding)
    else:
        parser.error("Supported inputs are EPUB, PDF, TXT and Markdown.")
    if dest.exists():
        parser.error("Choose a new reading directory. Existing files will be left untouched.")
    dest.mkdir(parents=True)
    for number, (title, location, text, visuals) in enumerate(units, 1):
        files = []
        for part, content in enumerate(chunks(text), 1):
            name = f"u{number:04d}-{part:02d}.txt"
            (dest / name).write_text(content, encoding="utf-8", newline="")
            files.append(name)
        book["units"].append({
            "title": title, "location": location, "parts": files, "chars": len(text),
            "visuals": list(dict.fromkeys(visuals)),
            "review": "文字很少，请核对原件" if len("".join(text.split())) < 30 else "",
        })
    if not book["units"]:
        parser.error("No reading units found. Check the source edition.")
    if fmt == ".epub":
        locations = {u["location"] for u in book["units"]}
        known = locations | {location.split("#", 1)[0] for location in locations}
        book["toc_to_check"] = [row for row in book["toc"] if row["location"] not in known]
    (dest / "index.json").write_text(json.dumps(book, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{book['title']} | {len(book['units'])} units | {dest / 'index.json'}")


if __name__ == "__main__":
    main()

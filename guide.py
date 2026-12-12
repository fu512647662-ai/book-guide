"""用阅读索引和自己的笔记生成可离线打开的 HTML 导读。"""

import argparse
import json
import re
from html import escape
from pathlib import Path


def render(index, notes):
    units = index["units"]
    links, body = [], []
    for i, note in enumerate(notes["sections"], 1):
        number = note["unit"]
        if type(number) is not int or not 1 <= number <= len(units):
            raise ValueError(f"第 {i} 条笔记的 unit 必须在 1 到 {len(units)} 之间")
        unit = units[number - 1]
        title = escape(note["title"])
        links.append(f'<a href="#s{i}">{title}</a>')
        body.append(f'<section id="s{i}"><h2>{title}</h2>')
        body.append(f'<p class="ref">单元 {number} · {escape(unit["location"])}</p>')
        body.append(f'<p>{escape(note["summary"])}</p>')
        if note.get("question"):
            body.append(f'<details><summary>{escape(note["question"])}</summary>'
                        f'<p>{escape(note["answer"])}</p></details>')
        body.append('</section>')
    if not body:
        raise ValueError("请在 sections 中至少写一条笔记")
    fields = {
        "TITLE": escape(notes.get("title") or index["title"]),
        "EDITION": f'阅读札记 · {len(links)} 则',
        "LEAD": escape(notes["lead"]),
        "BODY": '<nav aria-label="章节">' + "".join(links) + "</nav>" + "".join(body),
        "SOURCE": f'笔记所据版本 · {escape(index["title"])} · SHA-256 前 12 位 {escape(index["sha256"][:12])}',
    }
    template = Path(__file__).with_name("template.html").read_text(encoding="utf-8")
    return re.sub(r"{{([A-Z]+)}}", lambda m: fields[m[1]], template)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reading_dir", type=Path)
    parser.add_argument("notes", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html":
        parser.error("输出文件名需要以 .html 结尾")
    try:
        book = json.loads((args.reading_dir / "index.json").read_text(encoding="utf-8-sig"))
        notes = json.loads(args.notes.read_text(encoding="utf-8-sig"))
        html = render(book, notes)
        with args.output.open("x", encoding="utf-8") as out:
            out.write(html)
        print(args.output)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc))

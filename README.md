# 本地读书导读 · Book Guide

一本书拆成许多文本块后，最容易丢掉的是原文位置。Book Guide 把章节、页码或行号记进索引，再把你写的笔记、问题和答案排成一页能离线打开的中文导读。生成器只读索引和笔记，正文块保留在电脑上。

![本地读书导读运行示例](preview.png)

## 用两盆薄荷试一遍

需要 Python 3.11 或更新版本。以下命令均在本目录执行。随附的虚构日记和笔记只用标准库。

```sh
python prepare_book.py sample.md reading
python guide.py reading notes.json guide.html
```

打开 `guide.html`，点击“还有哪些解释”跳到第二条笔记，再点问题展开答案。两条笔记都指向同一篇日记的第一个阅读单元。重复试验请换新目录和文件名，脚本拒绝覆盖已有结果。

## 换成自己的材料

1. TXT、Markdown 可直接使用。处理 EPUB 时先执行 `python -m pip install lxml`，处理有文字层的 PDF 时执行 `python -m pip install pymupdf`。可选依赖需要自行安装，项目没有打包这些库。
2. 将第一条命令中的 `sample.md` 换成有权处理的本地文件，`reading` 换成新目录，例如 `reading-2`。纯文本默认识别 UTF-8 和带字节序标记的 UTF-16，其他编码可加 `--encoding gb18030` 等参数。
3. 依次阅读 `index.json` 中各个 `units` 指向的 `parts`。纯文本每 80 行一个单元，PDF 按文件页序，EPUB 按书内阅读顺序切分。单个文本块最多 5,500 字符。先核对 `gaps`、`toc_to_check`、`review`、`visuals` 中列出的疑点，再回看原文和图表。
4. 复制 [notes.json](notes.json) 写自己的笔记。`lead` 是导读开篇，`sections` 中每条需填 `unit`、`title`、`summary`。`unit` 是索引中从 **1** 开始的单元序号。自测用的 `question` 与 `answer` 可一起省略。所有字段以纯文本展示。
5. 运行 `python guide.py reading-2 my-notes.json my-guide.html`。可直接分发这一份 HTML。分享前检查书名、位置和笔记中是否仍有私人内容或无权转发的引文。

## 边界与验证

工具不联网找书、不代写摘要，也不做 OCR 或解密。扫描件、复杂排版、缺页和 EPUB 目录锚点需要人工核实。只处理可信文件。索引和分块含本地书籍信息与原文，请保留在本地。

运行 `python -B test_book.py -v` 可检查分块还原、笔记转义、单元编号和合成 EPUB。未安装 lxml 时会跳过 EPUB 用例。

## 许可

代码按 [MIT 许可证](LICENSE) 发布。

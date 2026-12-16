"""OCR prompt. Versioned with the service; the version is written into the output."""

PROMPT_VERSION = "ocr-2026-12-16.1"

OCR_PROMPT = """\
Transcribe this page into Markdown, exactly as written.

- Keep the reading order a person would use, including multi-column layouts.
- Headings as #, ##, ###. Lists as lists.
- Tables as Markdown tables. Keep every row and column; repeat merged cells in each cell they cover.
- For a chart, diagram or photo, write one line starting with "> Figure:" that says what it shows,
  including the numbers a chart displays.
- Do not translate, summarize, correct or add anything. Leave out page headers, footers and page numbers.
- If the page is blank, answer with nothing.
"""

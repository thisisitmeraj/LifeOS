from dataclasses import dataclass
from itertools import groupby


@dataclass(frozen=True)
class TextParagraph:
    text: str
    start_line: int
    end_line: int


def extract_text(content: bytes) -> list[TextParagraph]:
    """Extract UTF-8 paragraphs with inclusive, one-based source line ranges."""
    numbered_lines = enumerate(content.decode("utf-8-sig").splitlines(), start=1)
    paragraphs = []
    for has_text, lines in groupby(numbered_lines, key=lambda line: bool(line[1].strip())):
        if has_text:
            paragraph = list(lines)
            text = "\n".join(line for _, line in paragraph)
            paragraphs.append(TextParagraph(text, paragraph[0][0], paragraph[-1][0]))
    return paragraphs

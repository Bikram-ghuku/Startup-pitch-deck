"""
The shape of every agent's answer. The web app shows the first line large and the sections under it.
"""


def answer_format(sections: str) -> str:
    return f"""Write for a busy founder, in short everyday words, in exactly this form:
        - First line: your conclusion as one plain sentence of at most 22 words. No heading before it.
        - Then exactly {sections}. No more than that, even if there is more to say. Each starts with a line "### " and a heading of 2 to 5 words, followed by
          1 or 2 bullet points of at most 22 words each. The whole answer stays under 200 words.
        No tables, no bold, no other headings, nothing after the last section. Name the source of a figure
        in the same bullet."""

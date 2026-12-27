"""Puts the snake drawn by Platane/snk into my own frame, and counts the days.

    python design/snake.py today.svg out.svg

My work is in private repositories. While GitHub hides it, today's calendar is nearly empty,
so snake-2026.svg is used instead: the same calendar, from my own view on 27 December 2026.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent


def days(svg):
    return len(re.findall(r'<rect class="c c', svg))


def options(note):
    return dict(part.split("=", 1) for part in note.split()[1:])


snake = Path(sys.argv[1]).read_text("utf-8")
print("days with public activity:", days(snake))
if days(snake) < 100:
    snake = (HERE / "snake-2026.svg").read_text("utf-8")

frame = (HERE / "snake-frame.svg").read_text("utf-8")
count_note, snake_note = re.findall(r"<!--(count .*?|snake .*?)-->", frame)

o = options(count_note)
x, widths, number = float(o["x"]), o["widths"].split(","), ""
for digit in str(days(snake)):
    number += f'<use href="#d{digit}" x="{x:.1f}" y="{o["y"]}" fill="{o["fill"]}"/>'
    x += float(widths[int(digit)])
number += f'<use href="#unit" x="{x + float(o["gap"]):.1f}" y="{o["y"]}"/>'

# The empty edge around the calendar is cut off: it is 53 columns of 16, and the snake needs room above it.
o = options(snake_note)
view = (-4, -20, 852, 168)
height = float(o["width"]) * view[3] / view[2]
snake = re.sub(
    r"<svg [^>]*>",
    f'<svg x="{o["x"]}" y="{o["y"]}" width="{o["width"]}" height="{height:.1f}" viewBox="{view[0]} {view[1]} {view[2]} {view[3]}">',
    snake, count=1,
)
Path(sys.argv[2]).write_text(frame.replace(f"<!--{count_note}-->", number).replace(f"<!--{snake_note}-->", snake), "utf-8")

"""Draw ar.ico. One-shot; the ico is the artifact."""

import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
COLOR = (90, 196, 232, 255)
FILL = (18, 22, 28, 255)


def flake(size: int) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    margin = max(1, round(size * 0.06))
    draw.rounded_rectangle(
        (margin, margin, size - margin - 1, size - margin - 1),
        radius=max(2, round(size * 0.22)),
        fill=FILL,
    )
    center = size / 2
    arm = size * 0.28
    width = max(1, round(size * 0.06))
    for step in range(6):
        angle = math.radians(-90 + step * 60)
        tip_x = center + math.cos(angle) * arm
        tip_y = center + math.sin(angle) * arm
        draw.line((center, center, tip_x, tip_y), fill=COLOR, width=width)
        if size < 32:
            continue
        branch = arm * 0.26
        base_x = center + math.cos(angle) * arm * 0.58
        base_y = center + math.sin(angle) * arm * 0.58
        thin = max(1, width - 1)
        for turn in (-42, 42):
            side = angle + math.radians(turn)
            draw.line(
                (base_x, base_y, base_x + math.cos(side) * branch, base_y + math.sin(side) * branch),
                fill=COLOR,
                width=thin,
            )
    return image


master = flake(256)
master.save(ROOT / "ar-preview.png")
master.save(
    ROOT / "ar.ico",
    format="ICO",
    sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)],
)

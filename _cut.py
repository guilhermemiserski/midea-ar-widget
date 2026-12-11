from collections import deque
from PIL import Image

source = Image.open("product.jpg").convert("RGBA")
width, height = source.size
pixels = source.load()
cutoff = 105


def luma(x: int, y: int) -> float:
    red, green, blue, _alpha = pixels[x, y]
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


background = bytearray(width * height)
queue: deque[tuple[int, int]] = deque()
for x in range(width):
    queue.append((x, 0))
    queue.append((x, height - 1))
for y in range(height):
    queue.append((0, y))
    queue.append((width - 1, y))

while queue:
    x, y = queue.popleft()
    if x < 0 or y < 0 or x >= width or y >= height:
        continue
    index = y * width + x
    if background[index]:
        continue
    if luma(x, y) >= cutoff:
        continue
    background[index] = 1
    queue.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))

for y in range(height):
    for x in range(width):
        if not background[y * width + x]:
            continue
        red, green, blue, _alpha = pixels[x, y]
        touches_unit = False
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < width and 0 <= ny < height and not background[ny * width + nx]:
                touches_unit = True
                break
        level = luma(x, y)
        alpha = 0
        if touches_unit and level > 40:
            alpha = int(min(255, (level - 40) / (cutoff - 40) * 220))
        pixels[x, y] = (red, green, blue, alpha)

source.save("product.png")
check = Image.new("RGBA", source.size, (255, 0, 180, 255))
check.alpha_composite(source)
check.convert("RGB").save("_check.jpg", quality=85)
print("wrote")

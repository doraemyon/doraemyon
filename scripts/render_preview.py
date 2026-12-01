"""Create a portable animated preview for GitHub profile READMEs."""
from datetime import date, timedelta
import hashlib
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

WIDTH, HEIGHT, SCALE = 960, 228, 2
BACKGROUND = "#0d1117"


def rgb(color):
    return tuple(bytes.fromhex(color.lstrip("#")))


def blend(foreground, opacity, background=BACKGROUND):
    return tuple(round(a * opacity + b * (1 - opacity)) for a, b in zip(rgb(foreground), rgb(background)))


def font(size, weight=400):
    source = Path(__file__).resolve().parents[1] / "fonts/InterVariable.ttf"
    face = ImageFont.truetype(str(source), size*SCALE)
    axes = face.get_variation_axes()
    values = []
    for axis in axes:
        name = axis["name"].decode("ascii", errors="ignore").lower()
        value = weight if "weight" in name else size if "optical" in name else axis["default"]
        values.append(max(axis["minimum"], min(axis["maximum"], value)))
    face.set_variation_by_axes(values)
    return face


def write_gif(snapshot, output, palette, color_index, frame_count=48):
    backdrop = Image.new("RGBA", (WIDTH * SCALE, HEIGHT * SCALE), BACKGROUND)
    labels = ImageDraw.Draw(backdrop)
    def text(x, y, value, size, color="#9198a1", anchor="ls", weight=400):
        labels.text((x*SCALE, y*SCALE), value, fill=color, font=font(size,weight), anchor=anchor)

    number = f"{snapshot['total']:,}"
    text(26,33,number,22,"#f0f3f6",weight=600)
    suffix_x = 26 + labels.textlength(number,font=font(22,600))/SCALE + 8
    text(suffix_x,33,"contributions",14)
    first_date = date.fromisoformat(snapshot["start_date"])
    last_date = date.fromisoformat(snapshot["end_date"])
    text(934,31,f"{first_date.strftime('%b %Y')} – {last_date.strftime('%b %Y')}",12,anchor="rs")
    for weekday,label in [(1,"Mon"),(3,"Wed"),(5,"Fri")]:
        text(25,78+weekday*16+10,label,10)

    text(780,214,"Less",11)
    for index, color in enumerate(("#20262e",) + tuple(palette)):
        x = 816 + index*16
        labels.rounded_rectangle((x*SCALE,203*SCALE,(x+12)*SCALE-1,215*SCALE-1),radius=2.5*SCALE,fill=color)
    text(904,214,"More",11)

    cells = Image.new("RGBA", backdrop.size, (0, 0, 0, 0))
    squares = ImageDraw.Draw(cells)
    first = date.fromisoformat(snapshot["days"][0]["date"])
    origin = first - timedelta(days=(first.weekday()+1) % 7)
    last_month = None
    active = []
    for day in snapshot["days"]:
        current = date.fromisoformat(day["date"])
        week = (current-origin).days // 7
        row = (current.weekday()+1) % 7
        x, y = 63+week*16, 78+row*16
        month_key = (current.year, current.month)
        if row == 0 and month_key != last_month and (current-first).days <= len(snapshot["days"])-10 and (week > 0 or current.day <= 7):
            text(x, 63, current.strftime("%b"), 11)
            last_month = month_key
        fill = rgb("#20262e")
        if day["count"]:
            hue = palette[color_index(day["level"])]
            fill = rgb(hue)
            digest = hashlib.sha256(day["date"].encode("ascii")).digest()
            active.append((x, y, hue, digest[1]/255, 1 + digest[2] % 2))
        squares.rounded_rectangle((x*SCALE, y*SCALE, (x+12)*SCALE-1, (y+12)*SCALE-1), radius=2.5*SCALE, fill=fill+(255,))

    pad, side = 12, 36
    mask = Image.new("L", (side*SCALE, side*SCALE))
    ImageDraw.Draw(mask).rounded_rectangle((pad*SCALE, pad*SCALE, (pad+12)*SCALE-1, (pad+12)*SCALE-1), radius=2.5*SCALE, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(2.5*SCALE))
    palette_values = [rgb(BACKGROUND), rgb("#20262e"), rgb("#f0f3f6"), rgb("#9198a1")]
    for color in palette:
        palette_values.extend(blend(color, i/31) for i in range(32))
        palette_values.extend(blend(color, min(1, .7+.075*level)) for level in range(1,5))
    palette_values.extend(blend("#f0f3f6", i/64) for i in range(65))
    palette_values.extend(blend("#9198a1", i/16) for i in range(17))
    color_table = [channel for color in palette_values for channel in color]
    color_table.extend([0]*(768-len(color_table)))
    fixed_palette = Image.new("P", (1,1))
    fixed_palette.putpalette(color_table)
    frames = []
    for frame_number in range(frame_count):
        frame = backdrop.copy()
        for x, y, hue, phase, cycles in active:
            amplitude = .4+.58*(1-math.cos(2*math.pi*(frame_number/frame_count*cycles+phase)))/2
            glow = Image.new("RGBA", mask.size, rgb(hue)+(0,))
            glow.putalpha(mask.point(lambda value: min(255, round(value*amplitude*1.5))))
            frame.alpha_composite(glow, ((x-pad)*SCALE, (y-pad)*SCALE))
        frame.alpha_composite(cells)
        frame = frame.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        frames.append(frame.quantize(palette=fixed_palette, dither=Image.Dither.NONE))
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(output, save_all=True, append_images=frames[1:], duration=70,
                   loop=0, optimize=True, disposal=1)
    return output

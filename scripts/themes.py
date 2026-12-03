"""Shared SVG and raster themes. Color changes never alter contribution data."""

DARK = {"background": "#0d1117", "empty": "#20262e", "text": "#f0f3f6", "muted": "#9198a1"}
LIGHT = {"background": "#ffffff", "empty": "#eff2f5", "text": "#1f2328", "muted": "#59636e"}


def luminance(color):
    channels = [int(color[index:index+2], 16) / 255 for index in (1, 3, 5)]
    linear = [value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4 for value in channels]
    return sum(value * weight for value, weight in zip(linear, (.2126, .7152, .0722)))


def light_palette(palette):
    """Retain each hue while giving active squares contrast against white."""
    result = []
    for color in palette:
        original = [int(color[index:index+2], 16) for index in (1, 3, 5)]
        factor = 1.0
        while (1.05 / (luminance(color) + .05)) < 3.2:
            factor -= .01
            color = "#" + "".join(f"{round(channel * factor):02x}" for channel in original)
        result.append(color)
    return tuple(result)


def theme_values(theme, palette):
    if theme not in ("dark", "light"):
        raise ValueError("Raster theme must be dark or light.")
    values = dict(LIGHT if theme == "light" else DARK)
    values.update({f"level-{index}": color for index, color in enumerate(
        light_palette(palette) if theme == "light" else palette, 1
    )})
    return values


def apply_svg_theme(svg, theme, palette):
    if theme not in ("dark", "light", "auto"):
        raise ValueError("SVG theme must be dark, light or auto.")
    dark = theme_values("dark", palette)
    light = theme_values("light", palette)
    roles = {value: key for key, value in dark.items()}
    for element in svg.iter():
        fill = element.get("fill")
        if fill in roles:
            element.set("data-theme-fill", roles[fill])
    svg.set("data-theme", theme)
    def variables(values, scheme):
        return "svg.contribution-glow{color-scheme:" + scheme + ";" + "".join(
            f"--cg-{key}:{value};" for key, value in values.items()
        ) + "}"
    css = variables(light if theme == "light" else dark, "light" if theme == "light" else "dark")
    if theme == "auto":
        css += "@media(prefers-color-scheme:light){" + variables(light, "light") + "}"
    css += "".join(
        f'svg.contribution-glow [data-theme-fill="{key}"]{{fill:var(--cg-{key});}}' for key in dark
    )
    css += 'svg.contribution-glow .day:focus .base{stroke:var(--cg-text)}'
    css += 'svg.contribution-glow .day[data-count="0"]:hover .base{stroke:var(--cg-muted)}'
    svg.find("{http://www.w3.org/2000/svg}style").text += css
    return svg

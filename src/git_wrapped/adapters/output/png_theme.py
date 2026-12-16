from dataclasses import dataclass


Color = tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class PngTheme:
    background: Color
    card: Color
    card_alt: Color
    text: Color
    muted_text: Color
    accent: Color
    accent_alt: Color
    border: Color
    streak_colors: tuple[Color, Color, Color, Color, Color, Color]
    calendar_colors: tuple[Color, Color, Color, Color, Color, Color]
    language_colors: tuple[Color, ...]


EVERGREEN = PngTheme(
    background=(3, 3, 3),
    card=(14, 42, 34),
    card_alt=(18, 52, 42),
    text=(241, 249, 245),
    muted_text=(151, 181, 168),
    accent=(80, 214, 145),
    accent_alt=(245, 190, 74),
    border=(38, 78, 64),
    streak_colors=(
        (35, 61, 52),
        (47, 119, 81),
        (53, 151, 94),
        (63, 180, 111),
        (73, 205, 128),
        (104, 231, 157),
    ),
    calendar_colors=(
        (29, 54, 46),
        (35, 101, 69),
        (43, 132, 82),
        (52, 163, 97),
        (68, 196, 118),
        (94, 225, 144),
    ),
    language_colors=(
        (80, 214, 145),
        (245, 190, 74),
        (89, 172, 246),
        (212, 116, 240),
        (245, 116, 116),
        (91, 112, 104),
    ),
)

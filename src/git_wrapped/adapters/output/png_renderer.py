from __future__ import annotations

import io
import urllib.request
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

from ...domain.models.profile import ProfileOrigin
from ...domain.models.wrapped import WrappedProfile
from ...domain.ports.output import ForRenderingWrappedStats
from .png_theme import EVERGREEN, PngTheme

AvatarLoader = Callable[[str], Image.Image]
_MAX_AVATAR_BYTES = 5 * 1024 * 1024
_MAX_AVATAR_PIXELS = 4_000_000
_AVATAR_ERRORS = (OSError, ValueError, TimeoutError)
_RESAMPLE = Image.Resampling.LANCZOS
_CANVAS_WIDTH = 1080
_OUTER_MARGIN = 44
_CALENDAR_TOP = 1445
_CALENDAR_CELL = 17
_CALENDAR_GAP = 2
_CALENDAR_ROWS = 7
_FOOTER_GAP = 48
_FOOTER_FONT_SIZE = 20
_FOOTER_ICON_SIZE = 24


def load_avatar(url: str, timeout: float = 5.0) -> Image.Image:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Avatar URL must use HTTP(S) and include a hostname")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "git-wrapped/0.1"},
    )
    # The URL scheme and hostname are validated above. urllib is kept here to
    # avoid adding a runtime HTTP dependency.
    with urllib.request.urlopen(  # nosemgrep
        request, timeout=timeout
    ) as response:
        length = response.headers.get("Content-Length")
        if length is not None:
            try:
                content_length = int(length)
            except ValueError as error:
                raise ValueError("Invalid avatar Content-Length") from error
            if content_length > _MAX_AVATAR_BYTES:
                raise ValueError("Avatar response is too large")
        payload = response.read(_MAX_AVATAR_BYTES + 1)
    if len(payload) > _MAX_AVATAR_BYTES:
        raise ValueError("Avatar response is too large")
    try:
        with Image.open(io.BytesIO(payload)) as source:
            if source.width * source.height > _MAX_AVATAR_PIXELS:
                raise ValueError("Avatar dimensions are too large")
            source.verify()
        with Image.open(io.BytesIO(payload)) as source:
            avatar = ImageOps.exif_transpose(source).convert("RGBA")
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError("Avatar response is not a valid image") from error
    side = min(avatar.size)
    left = (avatar.width - side) // 2
    top = (avatar.height - side) // 2
    return avatar.crop((left, top, left + side, top + side))


class PngRenderer(ForRenderingWrappedStats):
    def __init__(
        self,
        year: int,
        output_dir: Path,
        theme: PngTheme = EVERGREEN,
        avatar_loader: AvatarLoader = load_avatar,
    ) -> None:
        self._year = year
        self._output_dir = output_dir
        self._theme = theme
        self._avatar_loader = avatar_loader
        self._font_cache: dict[
            tuple[int, bool], ImageFont.FreeTypeFont | ImageFont.ImageFont
        ] = {}
        self._github_mark_cache: dict[int, Image.Image] = {}

    def render(self, profile: WrappedProfile) -> Path | None:
        if not profile.statistics:
            return None

        canvas_height = self._required_height()
        image = Image.new(
            "RGB",
            (_CANVAS_WIDTH, canvas_height),
            self._theme.background,
        )
        draw = ImageDraw.Draw(image)
        self._draw_header(image, draw, profile)
        self._draw_contributions(draw, profile)
        self._draw_streak(draw, profile)
        self._draw_best_month(draw, profile)
        self._draw_best_day(draw, profile)
        self._draw_best_date(draw, profile)
        self._draw_languages(draw, profile)
        self._draw_calendar(draw, profile)
        self._draw_footer(draw, canvas_height)

        path = self._output_dir / f"git-wrapped-{self._year}.png"
        try:
            self._output_dir.mkdir(parents=True, exist_ok=True)
            image.save(path, format="PNG", optimize=True)
        except OSError:
            path.unlink(missing_ok=True)
            return None
        return path

    def _required_height(self) -> int:
        calendar_height = (
            _CALENDAR_ROWS * _CALENDAR_CELL
            + (_CALENDAR_ROWS - 1) * _CALENDAR_GAP
        )
        calendar_bottom = _CALENDAR_TOP + calendar_height
        footer_font = self._font(_FOOTER_FONT_SIZE, True)
        footer_box = footer_font.getbbox("github.com/erickisos/git_wrapped")
        footer_text_height = round(footer_box[3] - footer_box[1])
        footer_height = max(_FOOTER_ICON_SIZE, footer_text_height)
        return calendar_bottom + _FOOTER_GAP + footer_height + _OUTER_MARGIN

    def _font(
        self, size: int, bold: bool = False
    ) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        key = (size, bold)
        if key not in self._font_cache:
            names = (
                ("DejaVuSans-Bold.ttf", "Arial Bold.ttf")
                if bold
                else ("DejaVuSans.ttf", "Arial.ttf")
            )
            for name in names:
                try:
                    self._font_cache[key] = ImageFont.truetype(name, size)
                    break
                except OSError:
                    continue
            else:
                self._font_cache[key] = ImageFont.load_default()
        return self._font_cache[key]

    def _card(
        self,
        draw: ImageDraw.ImageDraw,
        box: tuple[int, int, int, int],
    ) -> None:
        draw.rounded_rectangle(
            box,
            radius=28,
            fill=self._theme.card,
            outline=self._theme.border,
            width=2,
        )

    def _label(
        self, draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str
    ) -> None:
        draw.text(
            xy,
            text,
            font=self._font(27, True),
            fill=self._theme.muted_text,
        )

    def _draw_header(
        self,
        image: Image.Image,
        draw: ImageDraw.ImageDraw,
        profile: WrappedProfile,
    ) -> None:
        draw.rounded_rectangle(
            (44, 44, 1036, 324), radius=34, fill=self._theme.card_alt
        )
        avatar = self._placeholder_avatar()
        avatar_url = next(
            (
                item.avatar
                for item in profile.statistics
                if item.avatar is not None
            ),
            None,
        )
        if avatar_url is not None:
            try:
                avatar = self._avatar_loader(avatar_url)
            except _AVATAR_ERRORS:
                pass
        avatar = ImageOps.fit(
            avatar.convert("RGBA"), (196, 196), method=_RESAMPLE
        )
        mask = Image.new("L", (196, 196), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 195, 195), fill=255)
        image.paste(avatar, (70, 86), mask)
        draw.text(
            (300, 104),
            f"GIT WRAPPED {self._year}",
            font=self._font(56, True),
            fill=self._theme.text,
        )
        self._draw_identities(draw, profile, 300, 194, 690)

    def _placeholder_avatar(self) -> Image.Image:
        image = Image.new("RGBA", (176, 176), self._theme.border + (255,))
        draw = ImageDraw.Draw(image)
        draw.ellipse((58, 34, 118, 94), fill=self._theme.muted_text)
        draw.ellipse((32, 98, 144, 190), fill=self._theme.muted_text)
        return image

    def _draw_identities(
        self,
        draw: ImageDraw.ImageDraw,
        profile: WrappedProfile,
        x: int,
        y: int,
        width: int,
    ) -> None:
        groups: dict[str, tuple[str, list[tuple[ProfileOrigin, str]]]] = {}
        for statistics in profile.statistics:
            key = statistics.username.casefold()
            if key not in groups:
                groups[key] = (statistics.username, [])
            providers = groups[key][1]
            provider = (statistics.origin, statistics.base_url)
            if provider not in providers:
                providers.append(provider)
        if not groups:
            draw.text(
                (x, y),
                "No profiles",
                font=self._font(32),
                fill=self._theme.muted_text,
            )
            return

        font = self._font(32, True)
        gap = 38
        badge_step = 48
        total_width = sum(
            len(providers) * badge_step
            + round(draw.textlength(username, font=font))
            + gap
            for username, providers in groups.values()
        )
        if total_width > width:
            font = self._font(27, True)

        right = x + width
        cursor = x
        items = list(groups.values())
        for index, (username, providers) in enumerate(items):
            for origin, _ in providers:
                self._provider_badge(draw, cursor, y, origin)
                cursor += badge_step
            remaining_groups = len(items) - index - 1
            reserved = remaining_groups * 84
            available = max(24, right - cursor - reserved)
            text = self._truncate(draw, username, available, font)
            draw.text(
                (cursor + 4, y + 3),
                text,
                font=font,
                fill=self._theme.text,
            )
            cursor += round(draw.textlength(text, font=font)) + gap

    def _github_mark(self, size: int) -> Image.Image:
        if size not in self._github_mark_cache:
            asset = Path(__file__).parents[2] / "assets" / "github-mark.png"
            data = asset.read_bytes()
            with Image.open(io.BytesIO(data)) as source:
                alpha = source.convert("RGBA").getchannel("A")
            self._github_mark_cache[size] = ImageOps.fit(
                alpha, (size, size), method=_RESAMPLE
            )
        return self._github_mark_cache[size]

    def _provider_badge(
        self,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        origin: ProfileOrigin | str,
    ) -> None:
        size = 40
        if origin in {
            ProfileOrigin.GITHUB,
            ProfileOrigin.GITHUB_ENTERPRISE,
        }:
            draw.bitmap(
                (x, y),
                self._github_mark(size),
                fill=self._theme.text,
            )
            if origin == ProfileOrigin.GITHUB_ENTERPRISE:
                draw.rounded_rectangle(
                    (x + 25, y + 25, x + 41, y + 41),
                    radius=4,
                    fill=(78, 91, 230),
                    outline=self._theme.text,
                    width=1,
                )
                draw.text(
                    (x + 29, y + 26),
                    "E",
                    font=self._font(10, True),
                    fill=(255, 255, 255),
                )
            return
        draw.ellipse((x, y, x + size, y + size), fill=self._theme.border)
        draw.text(
            (x + 13, y + 7),
            "?",
            font=self._font(20, True),
            fill=self._theme.text,
        )

    def _truncate(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        width: int,
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    ) -> str:
        if draw.textlength(text, font=font) <= width:
            return text
        shortened = text
        while (
            shortened and draw.textlength(shortened + "…", font=font) > width
        ):
            shortened = shortened[:-1]
        return shortened + "…" if shortened else ""

    def _draw_contributions(
        self, draw: ImageDraw.ImageDraw, profile: WrappedProfile
    ) -> None:
        self._card(draw, (44, 352, 614, 782))
        self._label(draw, (76, 388), "CONTRIBUTIONS")
        draw.text(
            (76, 432),
            f"{profile.contributions:,}",
            font=self._font(100, True),
            fill=self._theme.text,
        )
        maximum = max(profile.monthly_contributions, default=0)
        for index, count in enumerate(profile.monthly_contributions):
            height = 154 * count // maximum if maximum else 5
            x = 78 + index * 41
            draw.rounded_rectangle(
                (x, 720 - height, x + 28, 720),
                radius=9,
                fill=self._theme.accent,
            )
        draw.text(
            (76, 734), "JAN", font=self._font(17), fill=self._theme.muted_text
        )
        draw.text(
            (538, 734), "DEC", font=self._font(17), fill=self._theme.muted_text
        )

    def _draw_streak(
        self, draw: ImageDraw.ImageDraw, profile: WrappedProfile
    ) -> None:
        self._card(draw, (638, 352, 1036, 782))
        self._label(draw, (670, 388), "LONGEST STREAK")
        days = 0
        if profile.longest_streak is not None:
            days = (
                profile.longest_streak.end_date
                - profile.longest_streak.start_date
            ).days + 1
        value = f"{days} DAYS" if days else "N/A"
        draw.text(
            (670, 442), value, font=self._font(68, True), fill=self._theme.text
        )
        levels = self._streak_levels(days)
        for index, level in enumerate(levels):
            x = 670 + index * 48
            draw.rounded_rectangle(
                (x, 642, x + 40, 682),
                radius=9,
                fill=self._theme.streak_colors[level],
            )
        draw.text(
            (670, 706),
            "7-DAY PROGRESS",
            font=self._font(21),
            fill=self._theme.muted_text,
        )

    @staticmethod
    def _streak_levels(days: int) -> tuple[int, ...]:
        if days <= 0:
            return (0,) * 7
        level = min(5, (days - 1) // 7 + 1)
        remainder = days % 7
        if level == 5 and days >= 35:
            return (5,) * 7
        if remainder == 0:
            return (level,) * 7
        previous = max(0, level - 1)
        return (level,) * remainder + (previous,) * (7 - remainder)

    def _draw_best_month(
        self, draw: ImageDraw.ImageDraw, profile: WrappedProfile
    ) -> None:
        self._card(draw, (44, 810, 359, 1080))
        self._label(draw, (76, 844), "BEST MONTH")
        month = profile.busiest_month
        name = month.name.title() if month is not None else "N/A"
        total = profile.monthly_contributions[month - 1] if month else 0
        month_font = self._font(52, True)
        if draw.textlength(name, font=month_font) > 251:
            month_font = self._font(42, True)
        draw.text((76, 902), name, font=month_font, fill=self._theme.text)
        draw.text(
            (76, 1002),
            f"{total:,} contributions",
            font=self._font(24),
            fill=self._theme.muted_text,
        )

    def _draw_best_day(
        self, draw: ImageDraw.ImageDraw, profile: WrappedProfile
    ) -> None:
        self._card(draw, (383, 810, 698, 1080))
        self._label(draw, (415, 844), "BEST DAY")
        weekday = (
            profile.busiest_weekday.name.title()
            if profile.busiest_weekday is not None
            else "N/A"
        )
        weekday_font = self._font(52, True)
        if draw.textlength(weekday, font=weekday_font) > 251:
            weekday_font = self._font(40, True)
        draw.text(
            (415, 902),
            weekday,
            font=weekday_font,
            fill=self._theme.text,
        )
        draw.text(
            (415, 1002),
            "MOST ACTIVE WEEKDAY",
            font=self._font(17, True),
            fill=self._theme.muted_text,
        )

    def _draw_best_date(
        self, draw: ImageDraw.ImageDraw, profile: WrappedProfile
    ) -> None:
        self._card(draw, (722, 810, 1036, 1080))
        self._label(draw, (754, 844), "BEST DATE")
        busiest_day = profile.busiest_day
        day_text = busiest_day.strftime("%b %d") if busiest_day else "N/A"
        year_text = str(busiest_day.year) if busiest_day else ""
        count = (
            profile.daily_contributions.get(busiest_day, 0)
            if busiest_day is not None
            else 0
        )
        draw.text(
            (754, 894),
            day_text,
            font=self._font(50, True),
            fill=self._theme.text,
        )
        if year_text:
            draw.text(
                (756, 960),
                year_text,
                font=self._font(22, True),
                fill=self._theme.muted_text,
            )
        draw.text(
            (754, 1002),
            f"{count:,} contributions",
            font=self._font(22),
            fill=self._theme.accent,
        )

    def _draw_languages(
        self, draw: ImageDraw.ImageDraw, profile: WrappedProfile
    ) -> None:
        self._card(draw, (44, 1108, 1036, 1388))
        self._label(draw, (76, 1142), "LANGUAGES")
        usage = list(profile.language_usage.items())
        total = sum(count for _, count in usage)
        if total <= 0:
            draw.text(
                (76, 1200),
                "N/A",
                font=self._font(44, True),
                fill=self._theme.text,
            )
            return
        top = usage[:5]
        other = sum(count for _, count in usage[5:])
        segments = top + ([("Other", other)] if other else [])
        bar_left, bar_right = 76, 1004
        cursor = bar_left
        for index, (_, count) in enumerate(segments):
            end = (
                bar_right
                if index == len(segments) - 1
                else (cursor + round((bar_right - bar_left) * count / total))
            )
            draw.rectangle(
                (cursor, 1196, end, 1256),
                fill=self._theme.language_colors[index],
            )
            cursor = end
        cursor = 76
        row_y = 1280
        legend_font = self._font(21, True)
        for index, (language, count) in enumerate(segments):
            percent = count * 100 / total
            text = f"{language} {percent:.1f}%"
            text_width = round(draw.textlength(text, font=legend_font))
            if cursor > 76 and cursor + text_width > 1004:
                cursor = 76
                row_y += 32
            draw.text(
                (cursor, row_y),
                text,
                font=legend_font,
                fill=self._theme.language_colors[index],
            )
            cursor += text_width + 28

    def _draw_calendar(
        self, draw: ImageDraw.ImageDraw, profile: WrappedProfile
    ) -> None:
        start = date(self._year, 1, 1)
        end = date(self._year, 12, 31)
        grid_start = start - timedelta(days=(start.weekday() + 1) % 7)
        cell = _CALENDAR_CELL
        gap = _CALENDAR_GAP
        weeks = (end - grid_start).days // 7 + 1
        grid_width = weeks * cell + (weeks - 1) * gap
        left = (_CANVAS_WIDTH - grid_width) // 2
        top = _CALENDAR_TOP
        maximum = max(profile.daily_contributions.values(), default=0)
        current = grid_start
        while current <= end:
            week = (current - grid_start).days // 7
            weekday = (current.weekday() + 1) % 7
            if current >= start:
                count = profile.daily_contributions.get(current, 0)
                level = self._activity_level(count, maximum)
                x = left + week * (cell + gap)
                y = top + weekday * (cell + gap)
                draw.rounded_rectangle(
                    (x, y, x + cell, y + cell),
                    radius=4,
                    fill=self._theme.calendar_colors[level],
                )
            current += timedelta(days=1)

    @staticmethod
    def _activity_level(count: int, maximum: int) -> int:
        if count <= 0 or maximum <= 0:
            return 0
        return min(5, max(1, (count * 5 + maximum - 1) // maximum))

    def _draw_footer(
        self, draw: ImageDraw.ImageDraw, canvas_height: int
    ) -> None:
        text = "github.com/erickisos/git_wrapped"
        font = self._font(_FOOTER_FONT_SIZE, True)
        icon_size = _FOOTER_ICON_SIZE
        gap = 10
        text_box = font.getbbox(text)
        text_width = draw.textlength(text, font=font)
        text_height = round(text_box[3] - text_box[1])
        footer_height = max(icon_size, text_height)
        top = canvas_height - _OUTER_MARGIN - footer_height
        group_width = icon_size + gap + text_width
        left = (_CANVAS_WIDTH - group_width) / 2
        draw.bitmap(
            (round(left), top),
            self._github_mark(icon_size),
            fill=self._theme.muted_text,
        )
        text_y = top + (footer_height - text_height) / 2 - text_box[1]
        draw.text(
            (left + icon_size + gap, text_y),
            text,
            font=font,
            fill=self._theme.muted_text,
        )

"""
Olympic Medals Board - Displays medal table with scrolling display.
"""
import logging

from PIL import Image, ImageDraw

from boards.base_board import BoardBase
from . import __version__
from . import medals_worker

debug = logging.getLogger("scoreboard")

# Medal colors
COLOR_GOLD = (255, 215, 0)
COLOR_SILVER = (192, 192, 192)
COLOR_BRONZE = (205, 127, 50)
COLOR_WHITE = (255, 255, 255)
COLOR_BLACK = (0, 0, 0)

# Olympic ring colors (top: blue, black, red; bottom: yellow, green)
# Use gray instead of black so it's visible on the black background
RING_COLORS_TOP = [(0, 129, 188), (100, 100, 100), (226, 6, 19)]
RING_COLORS_BOT = [(245, 177, 0), (0, 159, 61)]

# Country flag colors: IOC code -> (background, text)
COUNTRY_COLORS = {
    "NOR": ((186, 12, 47), (255, 255, 255)),
    "USA": ((0, 40, 104), (255, 255, 255)),
    "CAN": ((255, 0, 0), (255, 255, 255)),
    "GER": ((255, 204, 0), (0, 0, 0)),
    "SUI": ((255, 0, 0), (255, 255, 255)),
    "AUT": ((237, 41, 57), (255, 255, 255)),
    "SWE": ((0, 106, 167), (254, 204, 2)),
    "FRA": ((0, 35, 149), (255, 255, 255)),
    "ITA": ((0, 140, 69), (255, 255, 255)),
    "JPN": ((188, 0, 45), (255, 255, 255)),
    "NED": ((255, 79, 0), (255, 255, 255)),
    "FIN": ((0, 47, 108), (255, 255, 255)),
    "CZE": ((17, 69, 126), (255, 255, 255)),
    "KOR": ((0, 71, 160), (255, 255, 255)),
    "CHN": ((222, 41, 16), (255, 215, 0)),
    "SLO": ((0, 51, 160), (255, 255, 255)),
    "POL": ((220, 20, 60), (255, 255, 255)),
    "GBR": ((0, 36, 125), (255, 255, 255)),
    "AUS": ((0, 0, 139), (255, 255, 255)),
    "NZL": ((0, 0, 102), (255, 255, 255)),
    "BUL": ((0, 150, 110), (255, 255, 255)),
    "SVK": ((0, 82, 147), (255, 255, 255)),
    "UKR": ((0, 87, 183), (255, 215, 0)),
    "LAT": ((155, 27, 48), (255, 255, 255)),
    "EST": ((0, 114, 206), (255, 255, 255)),
    "CRO": ((255, 0, 0), (255, 255, 255)),
    "ROU": ((0, 43, 127), (252, 209, 22)),
    "KAZ": ((0, 175, 202), (255, 255, 255)),
    "BLR": ((0, 100, 0), (255, 255, 255)),
    "LTU": ((0, 106, 68), (255, 255, 255)),
    "ESP": ((170, 21, 27), (255, 196, 0)),
}
DEFAULT_COUNTRY_COLOR = ((80, 80, 80), (255, 255, 255))


class OlympicMedalsBoard(BoardBase):
    """
    Olympic Medal Table Board.

    Displays the 2026 Winter Olympics medal table with country rankings,
    scrolling vertically like the standings board.
    """

    def __init__(self, data, matrix, sleepEvent):
        super().__init__(data, matrix, sleepEvent)

        self.board_name = "Olympic Medals"
        self.board_version = __version__
        self.board_description = "2026 Winter Olympics medal table"

        # Load config
        self.scroll_speed = self.get_config_value("scroll_speed", 0.12)
        self.rotation_rate = self.get_config_value("rotation_rate", 5)
        self.large_font = self.get_config_value("large_font", True)
        self.top_n = self.get_config_value("top_n", 0)
        self.refresh_minutes = self.get_config_value("refresh_minutes", 30)

        # Font sizing (same pattern as standings)
        if self.large_font and self.matrix.width >= 128:
            self.font = data.config.layout.font_large
            self.font_height = 13
            self.width_multiplier = 2
        else:
            self.font = data.config.layout.font
            self.font_height = 7
            self.width_multiplier = 1

        # Column layout - measure double-digit width to size columns properly
        wm = self.width_multiplier
        self.col_country_x = 1 * wm
        self.country_bg_width = 12 * wm
        # Column width = double-digit text width + 2px padding on each side
        dd_width = int(self.font.getlength("00"))
        self.col_width = dd_width + 4
        # Space columns evenly after the country code area
        col_start = self.country_bg_width + (3 * wm)
        self.col_gold_x = col_start
        self.col_silver_x = col_start + self.col_width + (2 * wm)
        self.col_bronze_x = col_start + 2 * (self.col_width + (2 * wm))

        # Initial data fetch
        medals_worker.fetch()

        # Schedule background refresh
        self.add_scheduled_job(
            medals_worker.fetch,
            "interval",
            job_id="olympic_medals_fetch",
            minutes=self.refresh_minutes,
        )

    def render(self):
        medals = medals_worker.get_cached()

        if not medals:
            debug.warning("Olympic medals board: no cached data available")
            return

        # Apply top_n filter
        if self.top_n > 0:
            medals = medals[: self.top_n]

        # +1 row for column header circles
        im_height = (len(medals) + 1) * self.font_height
        image = self._draw_medals_table(medals, im_height, self.matrix.width)

        # Show at top with sticky header
        i = 0
        self.matrix.draw_image((0, i), image)
        self._draw_sticky_header()
        self.matrix.render()
        self.sleepEvent.wait(5)

        # Scroll down
        while i > -(im_height - self.matrix.height) and not self.sleepEvent.is_set():
            i -= 1
            self.matrix.draw_image((0, i), image)
            self._draw_sticky_header()
            self.matrix.render()
            self.sleepEvent.wait(self.scroll_speed)

        # Pause at bottom
        self.sleepEvent.wait(self.rotation_rate)

    def _draw_sticky_header(self):
        """Draw sticky header with medal column indicators."""
        self.matrix.draw_rectangle(
            (0, 0), (self.matrix.width, self.font_height - 1), fill=COLOR_BLACK
        )
        header_image = Image.new("RGB", (self.matrix.width, self.font_height))
        header_draw = ImageDraw.Draw(header_image)
        self._draw_header_labels(header_draw, 0)
        self.matrix.draw_image((0, 0), header_image)

    def _draw_olympic_rings(self, draw, row_y):
        """Draw the Olympic rings in the top-left header area."""
        fh = self.font_height
        if fh >= 13:
            # Large font: 7px diameter rings
            d = 7
            step = 6        # horizontal center-to-center
            v_off = 4       # vertical offset for bottom row
            x0 = 2          # left margin
            y0 = row_y  # push to top edge to use all vertical space
        else:
            # Small font: 4px diameter rings
            d = 4
            step = 3
            v_off = 2
            x0 = 1
            y0 = row_y + (fh - (d + v_off)) // 2

        # Top row: blue, black, red
        for i, color in enumerate(RING_COLORS_TOP):
            x = x0 + i * step
            draw.ellipse([x, y0, x + d, y0 + d], outline=color)

        # Bottom row: yellow, green (offset between top rings)
        for i, color in enumerate(RING_COLORS_BOT):
            x = x0 + step // 2 + i * step
            draw.ellipse([x, y0 + v_off, x + d, y0 + v_off + d], outline=color)

    def _draw_header_labels(self, draw, row_y):
        """Draw Olympic rings + G/S/B/T column headers."""
        self._draw_olympic_rings(draw, row_y)

        wm = self.width_multiplier
        width = self.matrix.width
        cw = self.col_width
        top = row_y + self.font_height - 1

        labels = [
            (self.col_gold_x, COLOR_GOLD, "G", COLOR_BLACK),
            (self.col_silver_x, COLOR_SILVER, "S", COLOR_BLACK),
            (self.col_bronze_x, COLOR_BRONZE, "B", COLOR_WHITE),
        ]

        for x, bg_color, letter, text_color in labels:
            # Background rectangle spans the full column width
            draw.rectangle([x, row_y, x + cw - 1, top], fill=bg_color)
            # Center letter within the column
            letter_w = self.font.getlength(letter)
            text_x = x + (cw - letter_w) // 2
            draw.text((text_x, row_y), letter, font=self.font, fill=text_color)

        # Total: right-aligned, white on black
        t_width = self.font.getlength("T")
        draw.text(
            (width - t_width - (1 * wm), row_y), "T", font=self.font, fill=COLOR_WHITE
        )

    def _draw_medals_table(self, medals, img_height, width):
        """Draw the full medal table as a PIL image."""
        wm = self.width_multiplier
        image = Image.new("RGB", (width, img_height))
        draw = ImageDraw.Draw(image)

        row_pos = 0
        row_height = self.font_height
        top = row_height - 1

        # Row 0: Column header labels
        self._draw_header_labels(draw, row_pos)
        row_pos += row_height

        # Data rows
        for entry in medals:
            code = entry["code"]
            gold = str(entry["gold"])
            silver = str(entry["silver"])
            bronze = str(entry["bronze"])
            total = str(entry["total"])

            # Country code with colored background
            bg_color, txt_color = COUNTRY_COLORS.get(code, DEFAULT_COUNTRY_COLOR)
            draw.rectangle(
                [0, row_pos, self.country_bg_width, top + row_pos],
                fill=bg_color,
            )
            draw.text(
                (self.col_country_x, row_pos),
                code,
                fill=txt_color,
                font=self.font,
            )

            # Medal counts (white text, centered in column)
            cw = self.col_width
            for col_x, value in [
                (self.col_gold_x, gold),
                (self.col_silver_x, silver),
                (self.col_bronze_x, bronze),
            ]:
                val_w = self.font.getlength(value)
                draw.text(
                    (col_x + (cw - val_w) // 2, row_pos),
                    value, font=self.font, fill=COLOR_WHITE,
                )

            # Total (right-aligned)
            total_width = self.font.getlength(total)
            draw.text(
                (width - total_width - (1 * wm), row_pos),
                total,
                font=self.font,
                fill=COLOR_WHITE,
            )

            row_pos += row_height

        return image

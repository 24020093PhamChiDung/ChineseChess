import random
import threading
import time
import pygame

from constants import (
    ROWS, COLS, RED, BLACK, EMPTY,
    GENERAL, ADVISOR, ELEPHANT, ROOK, CANNON, HORSE, SOLDIER,
    PIECE_NAMES,
)
from board import Board, side_of

try:
    from alphabeta import get_best_move
    HAS_ALPHABETA = True
except ImportError:
    HAS_ALPHABETA = False

    def get_best_move(board, depth=3, player=None):
        moves = board.get_legal_moves(player)
        return (random.choice(moves) if moves else None), 0


HANZI_RED = {
    GENERAL: "帥", ADVISOR: "仕", ELEPHANT: "相",
    ROOK: "俥", CANNON: "炮", HORSE: "傌", SOLDIER: "兵",
}
HANZI_BLACK = {
    GENERAL: "將", ADVISOR: "士", ELEPHANT: "象",
    ROOK: "車", CANNON: "包", HORSE: "馬", SOLDIER: "卒",
}

# Bảng màu tông gỗ ấm sang trọng
BG_DARK_WOOD = (42, 26, 18)         # Nền gỗ gụ trầm bên ngoài
BG_WOOD_STRIPE = (49, 31, 22)       # Vân gỗ nền ngoài
BOARD_SHADOW = (24, 14, 9)          # Bóng đổ bàn cờ
WOOD_BASE = (212, 156, 98)          # Mặt bàn cờ gỗ hương
WOOD_GRAIN = (198, 140, 82)         # Vân gỗ mặt bàn cờ
WOOD_BORDER = (102, 58, 26)         # Khung viền bàn cờ
LINE_DARK = (86, 48, 20)            # Nét khắc bàn cờ
LINE_HIGHLIGHT = (238, 190, 136)    # Viền sáng khắc chìm
WATERMARK_COLOR = (166, 112, 62)    # Chữ chìm ở sông & tọa độ

IVORY_LIGHT = (250, 243, 226)       # Mặt quân cờ ngà voi
IVORY_SHADE = (222, 204, 172)       # Đế vát 3D quân cờ
RED_INK = (192, 26, 26)             # Mực đỏ son
BLACK_INK = (30, 28, 26)            # Mực tàu đen
CORNER_GREEN = (45, 235, 75)        # Góc vuông xanh lá nước đi
HINT_DOT = (45, 210, 75)            # Chấm gợi ý ô trống
CAPTURE_RING = (235, 55, 55)        # Vòng báo ăn quân

# Kích thước gọn gàng (tổng ~610 x 690 px, vừa vặn mọi màn hình laptop)
CELL_SIZE = 58
BOARD_PAD_X = 42
BOARD_PAD_Y = 48
OUTER_MARGIN = 18
PANEL_HEIGHT = 72
PIECE_RADIUS = 24

BOARD_BOX_W = BOARD_PAD_X * 2 + CELL_SIZE * (COLS - 1)
BOARD_BOX_H = BOARD_PAD_Y * 2 + CELL_SIZE * (ROWS - 1)
WINDOW_W = BOARD_BOX_W + OUTER_MARGIN * 2
WINDOW_H = BOARD_BOX_H + OUTER_MARGIN * 2 + PANEL_HEIGHT


def _load_cjk_font(size: int) -> tuple[pygame.font.Font, bool]:
    candidates = [
        "stkaiti", "kaiti", "dfkaisb", "simsun", "nsimsun",
        "microsoftyahei", "pingfangsc", "hiraginosansgb",
        "notoserifcjksc", "notosanscjksc", "wenquanyizenhei",
    ]
    available = set(pygame.font.get_fonts())
    for name in candidates:
        if name in available:
            return pygame.font.SysFont(name, size, bold=True), True
    return pygame.font.SysFont("arial,dejavusans,tahoma", max(13, size // 2), bold=True), False


class ChineseChessApp:
    def __init__(self, ai_depth: int = 3) -> None:
        pygame.init()
        pygame.display.set_caption("Cờ Tướng AI — Minimax & Alpha-Beta Pruning")
        self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
        self.clock = pygame.time.Clock()

        self.font_piece, self.use_hanzi = _load_cjk_font(29)
        self.font_river = pygame.font.SysFont("georgia,timesnewroman,dejavuserif", 24, bold=True, italic=True)
        self.font_coord = pygame.font.SysFont("arial,dejavusans", 13, bold=True)
        self.font_ui = pygame.font.SysFont("arial,dejavusans,tahoma", 16, bold=True)
        self.font_sub = pygame.font.SysFont("arial,dejavusans,tahoma", 12)
        self.font_btn = pygame.font.SysFont("arial,dejavusans,tahoma", 13, bold=True)

        # Dựng sẵn bề mặt nền ngoài và bàn cờ gỗ để chạy mượt 60 FPS
        self.bg_surface = self._build_outer_bg_surface()
        self.board_surface = self._build_wood_board_surface()

        self.board = Board()
        self.human_side = RED
        self.ai_side = BLACK
        self.ai_depth = ai_depth

        self.selected_pos = None
        self.legal_moves_cache = self.board.get_legal_moves(self.human_side)
        self.valid_targets = []
        self.last_move = None
        self.in_check = False
        self.game_over = False
        self.winner_text = ""

        self.ai_thinking = False
        self.ai_think_start = 0.0
        self.ai_last_time = 0.0
        self.ai_result = None
        self.ai_nodes = 0

        # Vùng nút bấm trên thanh trạng thái
        bar_y = WINDOW_H - PANEL_HEIGHT
        self.btn_undo = pygame.Rect(WINDOW_W - 178, bar_y + 18, 76, 34)
        self.btn_reset = pygame.Rect(WINDOW_W - 94, bar_y + 18, 76, 34)

    def grid_to_pixel(self, r: int, c: int) -> tuple[int, int]:
        x = OUTER_MARGIN + BOARD_PAD_X + c * CELL_SIZE
        y = OUTER_MARGIN + BOARD_PAD_Y + r * CELL_SIZE
        return x, y

    def pixel_to_grid(self, px: int, py: int):
        c = round((px - OUTER_MARGIN - BOARD_PAD_X) / CELL_SIZE)
        r = round((py - OUTER_MARGIN - BOARD_PAD_Y) / CELL_SIZE)
        if not self.board.in_bounds(r, c):
            return None
        gx, gy = self.grid_to_pixel(r, c)
        if (px - gx) ** 2 + (py - gy) ** 2 <= (PIECE_RADIUS + 4) ** 2:
            return (r, c)
        return None

    def _build_outer_bg_surface(self) -> pygame.Surface:
        """Tạo nền gỗ gụ trầm vân ngang + viền chỉ vàng đồng bao quanh cửa sổ."""
        surf = pygame.Surface((WINDOW_W, WINDOW_H))
        surf.fill(BG_DARK_WOOD)
        rng = random.Random(99)
        for y in range(0, WINDOW_H, 3):
            if rng.random() < 0.5:
                pygame.draw.line(surf, BG_WOOD_STRIPE, (0, y), (WINDOW_W, y), 1)
        # Viền chỉ trang trí sát mép cửa sổ
        pygame.draw.rect(surf, (95, 62, 36), (6, 6, WINDOW_W - 12, WINDOW_H - PANEL_HEIGHT - 10), 1, border_radius=12)
        # Bóng đổ mềm dưới bàn cờ
        pygame.draw.rect(
            surf, BOARD_SHADOW,
            (OUTER_MARGIN + 4, OUTER_MARGIN + 5, BOARD_BOX_W, BOARD_BOX_H),
            border_radius=14,
        )
        return surf

    def _draw_engraved_line(self, surf: pygame.Surface, p1: tuple[int, int], p2: tuple[int, int], width: int = 2) -> None:
        pygame.draw.line(surf, LINE_HIGHLIGHT, (p1[0] + 1, p1[1] + 1), (p2[0] + 1, p2[1] + 1), width)
        pygame.draw.line(surf, LINE_DARK, p1, p2, width)

    def _draw_star_marker(self, surf: pygame.Surface, r: int, c: int) -> None:
        x = BOARD_PAD_X + c * CELL_SIZE
        y = BOARD_PAD_Y + r * CELL_SIZE
        gap, length = 4, 9
        for dx in (-1, 1):
            for dy in (-1, 1):
                if (c == 0 and dx == -1) or (c == COLS - 1 and dx == 1):
                    continue
                sx, sy = x + dx * gap, y + dy * gap
                self._draw_engraved_line(surf, (sx, sy), (sx + dx * length, sy), 2)
                self._draw_engraved_line(surf, (sx, sy), (sx, sy + dy * length), 2)

    def _build_wood_board_surface(self) -> pygame.Surface:
        surf = pygame.Surface((BOARD_BOX_W, BOARD_BOX_H), pygame.SRCALPHA)

        pygame.draw.rect(surf, WOOD_BASE, (0, 0, BOARD_BOX_W, BOARD_BOX_H), border_radius=14)
        rng = random.Random(42)
        for y in range(6, BOARD_BOX_H - 6, 4):
            tone = WOOD_GRAIN if rng.random() < 0.45 else (220, 166, 108)
            pygame.draw.line(surf, tone, (8, y), (BOARD_BOX_W - 8, y), 1)
        pygame.draw.rect(surf, WOOD_BORDER, (0, 0, BOARD_BOX_W, BOARD_BOX_H), 4, border_radius=14)
        pygame.draw.rect(surf, LINE_HIGHLIGHT, (4, 4, BOARD_BOX_W - 8, BOARD_BOX_H - 8), 1, border_radius=11)

        x0, y0 = BOARD_PAD_X, BOARD_PAD_Y
        x1 = BOARD_PAD_X + (COLS - 1) * CELL_SIZE
        y1 = BOARD_PAD_Y + (ROWS - 1) * CELL_SIZE
        y_river_top = BOARD_PAD_Y + 4 * CELL_SIZE
        y_river_bot = BOARD_PAD_Y + 5 * CELL_SIZE

        pygame.draw.rect(surf, LINE_DARK, (x0 - 4, y0 - 4, (x1 - x0) + 8, (y1 - y0) + 8), 2)

        for r in range(ROWS):
            y = BOARD_PAD_Y + r * CELL_SIZE
            self._draw_engraved_line(surf, (x0, y), (x1, y), 2)

        for c in range(COLS):
            x = BOARD_PAD_X + c * CELL_SIZE
            if c == 0 or c == COLS - 1:
                self._draw_engraved_line(surf, (x, y0), (x, y1), 2)
            else:
                self._draw_engraved_line(surf, (x, y0), (x, y_river_top), 2)
                self._draw_engraved_line(surf, (x, y_river_bot), (x, y1), 2)

        for top_r, bot_r in ((0, 2), (7, 9)):
            px1, py1 = BOARD_PAD_X + 3 * CELL_SIZE, BOARD_PAD_Y + top_r * CELL_SIZE
            px2, py2 = BOARD_PAD_X + 5 * CELL_SIZE, BOARD_PAD_Y + bot_r * CELL_SIZE
            self._draw_engraved_line(surf, (px1, py1), (px2, py2), 2)
            self._draw_engraved_line(surf, (px2, py1), (px1, py2), 2)

        for sr, sc in [
            (2, 1), (2, 7), (7, 1), (7, 7),
            (3, 0), (3, 2), (3, 4), (3, 6), (3, 8),
            (6, 0), (6, 2), (6, 4), (6, 6), (6, 8),
        ]:
            self._draw_star_marker(surf, sr, sc)

        river_y = (y_river_top + y_river_bot) // 2
        wm_hi = self.font_river.render("Sở Hà   —   Hán Giới", True, LINE_HIGHLIGHT)
        wm_main = self.font_river.render("Sở Hà   —   Hán Giới", True, WATERMARK_COLOR)
        surf.blit(wm_hi, wm_hi.get_rect(center=(BOARD_BOX_W // 2 + 1, river_y + 1)))
        surf.blit(wm_main, wm_main.get_rect(center=(BOARD_BOX_W // 2, river_y)))

        for c in range(COLS):
            x = BOARD_PAD_X + c * CELL_SIZE
            top_txt = self.font_coord.render(str(c + 1), True, WATERMARK_COLOR)
            bot_txt = self.font_coord.render(str(COLS - c), True, WATERMARK_COLOR)
            surf.blit(top_txt, top_txt.get_rect(center=(x, y0 - 24)))
            surf.blit(bot_txt, bot_txt.get_rect(center=(x, y1 + 24)))

        return surf

    def draw_corner_brackets(self, r: int, c: int, color: tuple[int, int, int]) -> None:
        x, y = self.grid_to_pixel(r, c)
        d = PIECE_RADIUS + 3
        arm = 9
        corners = [
            ((x - d, y - d), (1, 1)),
            ((x + d, y - d), (-1, 1)),
            ((x - d, y + d), (1, -1)),
            ((x + d, y + d), (-1, -1)),
        ]
        for (cx, cy), (dx, dy) in corners:
            pygame.draw.line(self.screen, (20, 55, 25), (cx + 1, cy + 1), (cx + dx * arm + 1, cy + 1), 3)
            pygame.draw.line(self.screen, (20, 55, 25), (cx + 1, cy + 1), (cx + 1, cy + dy * arm + 1), 3)
            pygame.draw.line(self.screen, color, (cx, cy), (cx + dx * arm, cy), 3)
            pygame.draw.line(self.screen, color, (cx, cy), (cx, cy + dy * arm), 3)

    def draw_highlights(self) -> None:
        if self.last_move:
            (r1, c1), (r2, c2) = self.last_move
            self.draw_corner_brackets(r1, c1, CORNER_GREEN)
            self.draw_corner_brackets(r2, c2, CORNER_GREEN)

        if self.selected_pos:
            self.draw_corner_brackets(*self.selected_pos, (255, 230, 60))

        for tr, tc in self.valid_targets:
            x, y = self.grid_to_pixel(tr, tc)
            if self.board.grid[tr][tc] == EMPTY:
                pygame.draw.circle(self.screen, (25, 70, 30), (x + 1, y + 1), 7)
                pygame.draw.circle(self.screen, HINT_DOT, (x, y), 6)
            else:
                pygame.draw.circle(self.screen, CAPTURE_RING, (x, y), PIECE_RADIUS + 3, 3)

    def draw_pieces(self) -> None:
        for r in range(ROWS):
            for c in range(COLS):
                piece = self.board.grid[r][c]
                if piece == EMPTY:
                    continue
                x, y = self.grid_to_pixel(r, c)
                ink = RED_INK if piece > 0 else BLACK_INK

                pygame.draw.circle(self.screen, (72, 42, 18), (x + 2, y + 3), PIECE_RADIUS)
                pygame.draw.circle(self.screen, IVORY_SHADE, (x, y), PIECE_RADIUS)
                pygame.draw.circle(self.screen, IVORY_LIGHT, (x, y - 1), PIECE_RADIUS - 2)
                pygame.draw.circle(self.screen, (125, 105, 80), (x, y), PIECE_RADIUS, 2)
                pygame.draw.circle(self.screen, ink, (x, y - 1), PIECE_RADIUS - 4, 2)

                kind = abs(piece)
                if self.use_hanzi:
                    label = HANZI_RED[kind] if piece > 0 else HANZI_BLACK[kind]
                else:
                    label = PIECE_NAMES[kind]

                txt = self.font_piece.render(label, True, ink)
                self.screen.blit(txt, txt.get_rect(center=(x, y - 1)))

    def _draw_button(self, rect: pygame.Rect, label: str, enabled: bool = True) -> None:
        mouse_pos = pygame.mouse.get_pos()
        hovered = enabled and rect.collidepoint(mouse_pos)
        bg = (118, 72, 38) if hovered else ((86, 52, 28) if enabled else (55, 38, 26))
        border = (212, 168, 108) if enabled else (105, 85, 68)
        txt_color = (250, 240, 220) if enabled else (130, 120, 110)

        pygame.draw.rect(self.screen, bg, rect, border_radius=8)
        pygame.draw.rect(self.screen, border, rect, 1, border_radius=8)
        txt = self.font_btn.render(label, True, txt_color)
        self.screen.blit(txt, txt.get_rect(center=rect.center))

    def draw_status_bar(self) -> None:
        bar_y = WINDOW_H - PANEL_HEIGHT
        pygame.draw.rect(self.screen, (30, 18, 12), (0, bar_y, WINDOW_W, PANEL_HEIGHT))
        pygame.draw.line(self.screen, (125, 84, 46), (0, bar_y), (WINDOW_W, bar_y), 2)

        # Chấm tròn biểu thị phe đang đi
        dot_color = (230, 55, 55) if not self.ai_thinking else (70, 185, 255)
        pygame.draw.circle(self.screen, dot_color, (26, bar_y + 23), 6)

        if self.game_over:
            status = self.winner_text
            color = (255, 215, 70)
        elif self.ai_thinking:
            elapsed = time.time() - self.ai_think_start
            status = f"AI (Đen) đang tính toán... ({elapsed:.1f}s)"
            color = (130, 215, 255)
        else:
            warn = " — CHIẾU TƯỚNG!" if self.in_check else ""
            status = f"Lượt của bạn (Đỏ){warn}"
            color = (255, 110, 110) if self.in_check else (248, 240, 226)

        self.screen.blit(self.font_ui.render(status, True, color), (40, bar_y + 13))

        mode = f"Alpha-Beta (d={self.ai_depth})" if HAS_ALPHABETA else "AI Test"
        stats = f" • {self.ai_nodes:,} nodes ({self.ai_last_time:.2f}s)" if self.ai_nodes > 0 else ""
        hint = f"{mode}{stats}  |  Phím: [U] Đi lại  [R] Ván mới"
        self.screen.blit(self.font_sub.render(hint, True, (195, 176, 152)), (20, bar_y + 43))

        # Nút bấm chuột trực tiếp
        can_undo = (not self.ai_thinking) and len(self.board.move_history) >= 2
        self._draw_button(self.btn_undo, "Đi lại (U)", enabled=can_undo)
        self._draw_button(self.btn_reset, "Ván mới", enabled=not self.ai_thinking)

    def reset_game(self) -> None:
        if self.ai_thinking:
            return
        self.board.reset()
        self.selected_pos = None
        self.legal_moves_cache = self.board.get_legal_moves(self.human_side)
        self.valid_targets = []
        self.last_move = None
        self.in_check = False
        self.game_over = False
        self.winner_text = ""
        self.ai_nodes = 0
        self.ai_last_time = 0.0

    def undo_turn(self) -> None:
        if self.ai_thinking or len(self.board.move_history) < 2:
            return
        self.board.undo_move()
        self.board.undo_move()
        self.selected_pos = None
        self.valid_targets = []
        self.game_over = False
        self.winner_text = ""
        self.legal_moves_cache = self.board.get_legal_moves(self.human_side)
        self.in_check = self.board.is_in_check(self.human_side)
        if self.board.move_history:
            m = self.board.move_history[-1]
            self.last_move = ((m[0], m[1]), (m[2], m[3]))
        else:
            self.last_move = None

    def start_ai_thread(self) -> None:
        self.ai_thinking = True
        self.ai_think_start = time.time()
        self.ai_result = None

        def worker():
            try:
                move, nodes = get_best_move(self.board, depth=self.ai_depth, player=self.ai_side)
                self.ai_result = (move, nodes)
            except Exception as e:
                print(f"[LỖI AI]: {e}")
                moves = self.board.get_legal_moves(self.ai_side)
                self.ai_result = (random.choice(moves) if moves else None), 0

        threading.Thread(target=worker, daemon=True).start()

    def apply_ai_move_if_ready(self) -> None:
        if not self.ai_thinking or self.ai_result is None:
            return
        move, nodes = self.ai_result
        self.ai_thinking = False
        self.ai_last_time = time.time() - self.ai_think_start
        self.ai_result = None
        self.ai_nodes = nodes

        if move is None:
            self.game_over = True
            self.winner_text = "CHIẾU BÍ! Bạn (Đỏ) thắng!"
            return

        self.board.make_move(move)
        self.last_move = move
        self.legal_moves_cache = self.board.get_legal_moves(self.human_side)
        self.in_check = self.board.is_in_check(self.human_side)

        if len(self.legal_moves_cache) == 0:
            self.game_over = True
            self.winner_text = "CHIẾU BÍ! AI (Đen) thắng!"

    def handle_click(self, pos) -> None:
        # Kiểm tra click vào 2 nút bấm trên thanh công cụ trước
        if self.btn_undo.collidepoint(pos):
            self.undo_turn()
            return
        if self.btn_reset.collidepoint(pos):
            self.reset_game()
            return

        if self.game_over or self.ai_thinking or self.board.current_player != self.human_side:
            return

        cell = self.pixel_to_grid(*pos)
        if cell is None:
            self.selected_pos = None
            self.valid_targets = []
            return

        r, c = cell
        if side_of(self.board.grid[r][c]) == self.human_side:
            self.selected_pos = (r, c)
            self.valid_targets = [dst for (src, dst) in self.legal_moves_cache if src == (r, c)]
            return

        if self.selected_pos and (r, c) in self.valid_targets:
            move = (self.selected_pos, (r, c))
            self.board.make_move(move)
            self.last_move = move
            self.selected_pos = None
            self.valid_targets = []
            self.in_check = False

            if self.board.is_checkmate(self.ai_side):
                self.game_over = True
                self.winner_text = "CHIẾU BÍ! Bạn (Đỏ) thắng!"
            else:
                self.start_ai_thread()

    def run(self) -> None:
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_r:
                        self.reset_game()
                    elif event.key == pygame.K_u:
                        self.undo_turn()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.handle_click(event.pos)

            self.apply_ai_move_if_ready()

            self.screen.blit(self.bg_surface, (0, 0))
            self.screen.blit(self.board_surface, (OUTER_MARGIN, OUTER_MARGIN))
            self.draw_pieces()
            self.draw_highlights()
            self.draw_status_bar()

            pygame.display.flip()
            self.clock.tick(60)

        pygame.quit()
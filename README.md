# Cờ Tướng AI (Chinese Chess / Xiangqi) — Minimax & Alpha-Beta Pruning

Dự án bài tập lớn học phần **Trí tuệ Nhân tạo** (Phần mở rộng bài toán trò chơi đối kháng quy mô lớn), xây dựng tác nhân AI chơi **Cờ Tướng (Xiangqi)** trực tiếp với người dùng trên giao diện đồ họa **Pygame**.

Hệ thống kết hợp thuật toán **Minimax + Cắt tỉa Alpha-Beta** cùng các kỹ thuật tối ưu chuyên sâu cho cờ đối kháng gồm: **Sắp xếp nước đi MVV-LVA**, **Quiescence Search** (tìm kiếm yên tĩnh), **Hàm lượng giá Piece-Square Tables (PST)**, **Thư viện khai cuộc (Opening Book)** và **Xử lý đa luồng bất đồng bộ (Multithreading)**.

---

## 1. Giới thiệu bài toán & Thách thức kỹ thuật

So với Tic-Tac-Toe, Cờ Tướng có độ phức tạp không gian trạng thái lớn hơn rất nhiều:
* **Kích thước bàn cờ:** $10 \times 9$ (90 giao điểm), 32 quân cờ thuộc 7 chủng loại với quy tắc di chuyển và ràng buộc khác nhau.
* **Hệ số phân nhánh trung bình (Branching Factor):** Khoảng $35 - 40$ nước đi hợp lệ mỗi lượt, độ sâu trung bình một ván đấu từ $60 - 100$ nước, tạo ra không gian trạng thái lên tới $\approx 10^{150}$.
* **Các luật đặc thù:** Cản chân Mã, chèn mắt Tượng, Pháo ăn quân qua 1 ngòi, Tốt qua sông mới được đi ngang, giới hạn phạm vi Sĩ/Tướng trong cung $3 \times 3$ và luật chống lộ mặt Tướng trên cùng cột dọc.

---

## 2. Kiến trúc hệ thống & Thuật toán áp dụng

### 2.1. Biểu diễn bàn cờ & Luật di chuyển (`constants.py`, `board.py`)
* **Mã hóa trạng thái:** Sử dụng mảng 2 chiều $10 \times 9$ với số nguyên có dấu (`+` cho quân Đỏ / Người chơi, `-` cho quân Đen / AI, `0` cho ô trống) giúp kiểm tra cùng phe/khác phe nhanh bằng phép nhân dấu (`p1 * p2 > 0`).
* **Sinh nước đi & Kiểm tra chiếu:**
  * Sinh nước đi giả hợp lệ (`get_pseudo_legal_moves`) cho từng loại quân.
  * Lọc nước đi hợp lệ (`get_legal_moves`) bằng cách đi thử (`make_move`), kiểm tra an toàn của Tướng (`is_in_check` — bao gồm cả luật hai Tướng đối mặt nhau trên cột dọc không có quân cản) và hoàn tác trạng thái (`undo_move`).

### 2.2. Hàm lượng giá thế cờ & Khai cuộc (`evaluate.py`, `opening_book.py`)
* **Hàm lượng giá tĩnh (`evaluate_board`):**
  $$\text{Score}(\text{state}) = \sum_{p \in \text{AI}} \big(V(p) + \text{PST}_p[r'][c]\big) - \sum_{q \in \text{Human}} \big(V(q) + \text{PST}_q[r'][c]\big)$$
  * $V(p)$: Giá trị vật chất cơ bản của quân cờ (Xe $\gg$ Pháo $\approx$ Mã $>$ Sĩ $\approx$ Tượng $>$ Tốt).
  * $\text{PST}_p[r'][c]$: Điểm thưởng/phạt theo vị trí chiến thuật trên bàn cờ $10 \times 9$ (ví dụ: Pháo đầu cột giữa, Mã kiểm soát trung tâm, Xe chiếm hàng thoáng/sát đáy địch, Tốt qua sông áp sát cung). Với quân Đen, chỉ số hàng được lật đối xứng theo công thức $r' = 9 - r$.
* **Thư viện khai cuộc (`opening_book.py`):** Lưu trữ các thế trận khai cuộc kinh điển (Pháo đầu, Bình phong mã, Phi tượng cuộc...), giúp AI phản hồi tức thì ở những nước đầu ván mà không tốn thời gian duyệt cây.

### 2.3. Tìm kiếm Minimax & Cắt tỉa Alpha-Beta (`alphabeta.py`)
* **Cắt tỉa Alpha-Beta:** Loại bỏ sớm các nhánh chắc chắn không cải thiện được kết quả của nút cha ($\alpha \ge \beta$), giảm mạnh số nút cần duyệt so với Minimax thuần.
* **Sắp xếp nước đi (MVV-LVA Move Ordering):**
  * Các nước ăn quân luôn được ưu tiên duyệt trước theo công thức **MVV-LVA** (*Most Valuable Victim – Least Valuable Attacker*): $\text{Base} + 10 \times V(\text{victim}) - V(\text{attacker})$.
  * Các nước không ăn quân được sắp xếp theo độ chênh lệch điểm vị trí $\text{PST}(r_2, c_2) - \text{PST}(r_1, c_1)$.
  * Việc sắp xếp nước mạnh lên đầu giúp cắt tỉa $\alpha-\beta$ xảy ra sớm nhất có thể.
* **Quiescence Search (Tìm kiếm yên tĩnh):** Tại độ sâu `depth = 0`, thay vì dừng đánh giá ngay khi đang giữa chuỗi đổi quân (tránh hiệu ứng *"mù chân trời"* — Horizon Effect), thuật toán tiếp tục mở rộng riêng các nước ăn quân cho tới khi thế cờ ổn định.
* **Chống lặp nước đi (Repetition Penalty):** Ghi nhận lịch sử các thế cờ đã xuất hiện trong ván và phạt điểm nếu AI lặp lại thế cờ cũ, tránh tình trạng đi qua đi lại vô hạn.

### 2.4. Giao diện đồ họa & Đa luồng AI (`gui.py`, `main.py`)
* **Đồ họa phong cách bàn cờ truyền thống:**
  * Nền gỗ gụ trầm vân tự nhiên bên ngoài kết hợp mặt bàn cờ gỗ hương khắc chìm *"Sở Hà — Hán Giới"*, 2 cung Tướng $3 \times 3$, dấu hoa thị vị trí Pháo/Tốt và hệ tọa độ cột `1..9` / `9..1`.
  * Quân cờ ngà voi 3D đổ bóng, hiển thị chữ Hán chuẩn cho hai phe Đỏ (`帥, 仕, 相, 俥, 炮, 傌, 兵`) và Đen (`將, 士, 象, 車, 包, 馬, 卒`); tự động chuyển sang chữ Việt có dấu nếu máy thiếu font CJK.
  * Đánh dấu nước vừa đi bằng **4 góc vuông xanh lá phát sáng**, khoanh vàng quân đang chọn, hiển thị chấm xanh ô đi hợp lệ và vòng đỏ quân có thể ăn.
* **Xử lý bất đồng bộ (`threading.Thread`):** Quá trình tính toán của AI chạy trên luồng nền riêng biệt trên bản sao bàn cờ (`copy.deepcopy`), đảm bảo cửa sổ Pygame luôn mượt mà ở 60 FPS, hiển thị bộ đếm thời gian suy nghĩ và số nút đã duyệt.

---

## 3. Cấu trúc thư mục dự án

```text
ChineseChess/
├── main.py             # Điểm khởi chạy chính của ứng dụng (ChineseChessApp)
├── gui.py              # Giao diện đồ họa Pygame, xử lý sự kiện chuột/phím & luồng AI
├── constants.py        # Hằng số kích thước bàn cờ (10x9), mã quân cờ, điểm quân lực
├── board.py            # Trạng thái bàn cờ, luật di chuyển 7 loại quân, chiếu & chiếu bí
├── evaluate.py         # Hàm lượng giá thế cờ & 7 ma trận điểm vị trí chiến thuật (PST)
├── opening_book.py     # Thư viện nước đi khai cuộc mẫu
├── alphabeta.py        # Thuật toán Minimax + Alpha-Beta, MVV-LVA, Quiescence Search
└── README.md           # Tài liệu mô tả kiến trúc, tính năng và hướng dẫn cài đặt
```

---

## 4. Yêu cầu hệ thống & Hướng dẫn cài đặt

* **Ngôn ngữ:** Python 3.10 trở lên (khuyến nghị **Python 3.11**).
* **Thư viện cần thiết:** `pygame`

Cài đặt thư viện bằng `pip`:

```bash
pip install pygame
```

---

## 5. Hướng dẫn chạy & Điều khiển trong game

Di chuyển vào thư mục `ChineseChess/` và khởi chạy chương trình:

```bash
cd ChineseChess
python main.py
```

*(Có thể điều chỉnh độ sâu tìm kiếm của AI trong `main.py` thông qua tham số `ai_depth=3`, khuyến nghị `2` hoặc `3` để cân bằng giữa tốc độ phản hồi và sức mạnh AI).*

### Bảng điều khiển & Phím tắt
| Thao tác / Phím | Chức năng |
| :--- | :--- |
| **Click chuột trái** | Chọn quân cờ của bạn (quân Đỏ) và click vào ô gợi ý hợp lệ để di chuyển |
| **`U` (hoặc nút `Đi lại (U)`)** | Hoàn tác 1 lượt đi đầy đủ (lùi lại cả nước của AI và nước của người chơi) |
| **`R` (hoặc nút `Ván mới`)** | Khởi tạo lại ván đấu mới từ đầu |
| **`ESC`** | Thoát khỏi chương trình |

---

## 6. Phân công nhiệm vụ nhóm (4 thành viên)

| Thành viên | Module phụ trách | Nội dung thực hiện |
| :--- | :--- | :--- |
| **Thành viên 1** | `constants.py`, `board.py` | Thiết kế cấu trúc dữ liệu bàn cờ, cài đặt luật di chuyển 7 loại quân Cờ tướng, kiểm tra chiếu tướng, lộ mặt tướng và chiếu bí. |
| **Thành viên 2** | `evaluate.py`, `opening_book.py` | Xây dựng hệ thống điểm quân lực, 7 ma trận vị trí chiến thuật (PST), hàm lượng giá thế cờ và thư viện khai cuộc. |
| **Thành viên 3** | `alphabeta.py` | Cài đặt thuật toán Minimax + Cắt tỉa Alpha-Beta, sắp xếp nước đi MVV-LVA, Quiescence Search và cơ chế chống lặp nước đi. |
| **Thành viên 4** | `gui.py`, `main.py`, `README.md` | Thiết kế giao diện đồ họa Pygame (bàn cờ gỗ, quân cờ 3D, hiệu ứng nước đi, luồng chạy AI bất đồng bộ), tích hợp toàn hệ thống và viết tài liệu. |
# Bài thực hành 04: Định danh (Naming)

Chương trình Python mô phỏng **hệ thống quản lý và định vị các ô tô kết nối mạng** trong môn Hệ thống phân tán, cài đặt đầy đủ **5 phương pháp tìm kiếm theo định danh** trên hệ thống gồm 4 nút mạng có định danh `3`, `9`, `17` và `25`.

---

## 1. Kiến trúc hệ thống

### 4 nút mạng (ID: `3`, `9`, `17`, `25`)

| Nút | Tên trạm mạng | Khu vực (Hierarchical) | Nhóm Multicast | Vòng Chord (`m = 5, mod 32`) |
| :---: | :--- | :---: | :---: | :--- |
| **3** | Trạm mạng 3 (Hà Nội) | `ZONE_A` (`DIR_A`) | `GROUP_NORTH` | `Pred = 25`, `Succ = 9` — quản lý `(25, 3]` |
| **9** | Trạm mạng 9 (Hải Phòng) | `ZONE_A` (`DIR_A`) | `GROUP_NORTH` | `Pred = 3`, `Succ = 17` — quản lý `(3, 9]` |
| **17** | Trạm mạng 17 (Đà Nẵng) | `ZONE_B` (`DIR_B`) | `GROUP_SOUTH` | `Pred = 9`, `Succ = 25` — quản lý `(9, 17]` |
| **25** | Trạm mạng 25 (TP.HCM) | `ZONE_B` (`DIR_B`) | `GROUP_SOUTH` | `Pred = 17`, `Succ = 3` — quản lý `(17, 25]` |

### Cây thư mục phân cấp (Hierarchical)
```text
              [ROOT]
             /      \
        [DIR_A]    [DIR_B]
        /    \      /    \
    [N3]    [N9] [N17]  [N25]
```

### Dữ liệu khởi tạo (5 ô tô kết nối — thỏa mãn ≥ 4 xe)

| Định danh | Dòng xe | Biển số | Nút khởi tạo / Home | Địa chỉ truy cập ban đầu | Khóa Chord (`SHA-1 mod 32`) |
| :--- | :--- | :--- | :---: | :--- | :--- |
| `CAR-01` | VinFast VF8 | `30A-123.45` | `3` | `10.0.3.101:8080` | `key = 9` → **Nút 9** |
| `CAR-02` | Hyundai Ioniq 5 | `15A-678.90` | `9` | `10.0.9.102:8080` | `key = 27` → **Nút 3** |
| `CAR-03` | Toyota Camry Hybrid | `43A-246.80` | `17` | `10.0.17.103:8080` | `key = 19` → **Nút 25** |
| `CAR-04` | Tesla Model 3 | `51H-135.79` | `25` | `10.0.25.104:8080` | `key = 28` → **Nút 3** |
| `CAR-05` | Mazda CX-5 | `29K-888.66` | `9` | `10.0.9.105:8080` | `key = 7` → **Nút 9** |

---

## 2. Các chức năng đã cài đặt

1. **Yêu cầu 1 — Quản lý ô tô & mô phỏng di chuyển**:
   - Thêm, xóa, liệt kê ô tô và trạng thái các nút mạng.
   - Di chuyển ô tô giữa các nút `3`, `9`, `17`, `25`, tự động cấp phát địa chỉ truy cập mới (`10.0.<node_id>.<host>:8080`) và đồng bộ hóa đồng thời trên tất cả cấu trúc định vị (local table, multicast group, forwarding pointers, home registry, DHT Chord, cây Hierarchical theo LCA).
2. **Yêu cầu 2 — 5 phương pháp tìm kiếm ô tô theo định danh**:
   - **Broadcast / Multicast**: Tìm kiếm trên toàn mạng (4 nút) hoặc trong nhóm nút (`GROUP_NORTH` / `GROUP_SOUTH`).
   - **Forwarding Pointers**: Lần theo chuỗi con trỏ chuyển tiếp được để lại dọc lộ trình di chuyển (có chống vòng lặp khi xe quay về nút cũ).
   - **Home-based**: Truy vấn nút gốc (Home Node) lấy địa chỉ tạm trú (care-of address) rồi liên hệ trực tiếp nút hiện tại.
   - **DHT – Chord (Successor-based)**: Băm định danh bằng `SHA-1 mod 32` và duyệt vòng theo liên kết `Successor` (`3 -> 9 -> 17 -> 25 -> 3`).
   - **Hierarchical**: Đi lên từ nút lá truy vấn đến khi gặp bản ghi trên cây thư mục, sau đó đi xuống nút lá đang chứa ô tô.
3. **Yêu cầu 3 — Mô phỏng di chuyển ≥ 3 nút mạng & so sánh**:
   - Mô phỏng `CAR-01` di chuyển: `Nút 3 -> Nút 9 -> Nút 17 -> Nút 25` (địa chỉ cập nhật từ `10.0.3.101:8080` thành `10.0.25.101:8080`).
   - Hiển thị chi tiết từng bước tìm kiếm và bảng so sánh số nút cần liên hệ qua nhiều điểm truy vấn (`Nút 3`, `Nút 17`, `Nút 9`) cũng như theo số lần di chuyển (`1`, `2`, `3` lần).

---

## 3. Kết quả thực nghiệm (Yêu cầu 3)

Sau khi `CAR-01` di chuyển `3 -> 9 -> 17 -> 25` (địa chỉ hiện tại: `10.0.25.101:8080`):

### Kịch bản A (Chính) — Truy vấn từ Nút 3 (Nút gốc, khác khu vực với Nút 25)

| Phương pháp | Kết quả | Số nút liên hệ | Hops | Lộ trình các nút đã liên hệ |
| :--- | :---: | :---: | :---: | :--- |
| **Broadcast** | Tìm thấy | `4` | `3` | `Node 3 -> Node 9 -> Node 17 -> Node 25` |
| **Multicast (`GROUP_SOUTH`)** | Tìm thấy | `2` | `2` | `Node 17 -> Node 25` |
| **Forwarding Pointers** | Tìm thấy | `4` | `3` | `Node 3 -> Node 9 -> Node 17 -> Node 25` |
| **Home-based** | Tìm thấy | `2` | `1` | `Node 3 -> Node 25` |
| **DHT - Chord (Successor)** | Tìm thấy | `2` | `1` | `Node 3 -> Node 9` |
| **Hierarchical** | Tìm thấy | `5 (2N + 3D)` | `4` | `NODE_3 -> DIR_A -> ROOT -> DIR_B -> NODE_25` |

### So sánh số nút liên hệ từ 3 điểm truy vấn khác nhau

| Phương pháp | Từ Nút 3 (Home, khác vùng) | Từ Nút 17 (Cùng vùng `DIR_B`) | Từ Nút 9 (Khác vùng, ≠ Home) | Độ phức tạp lý thuyết |
| :--- | :---: | :---: | :---: | :--- |
| **Broadcast** | 4 | 4 | 4 | $O(N)$ |
| **Multicast** | 2 | 2 | 2 | $O(\|G\|)$ |
| **Forwarding Pointers** | 4 | 4 | 4 | $O(k)$ (số lần di chuyển) |
| **Home-based** | 2 | 3 | 3 | $O(1)$ (2–3 nút) |
| **DHT - Chord (Successor)** | 2 | 4 | 1 | $O(N)$ Successor ($O(\log N)$ với Finger Table) |
| **Hierarchical** | 5 (2N+3D) | **3 (2N+1D)** | 5 (2N+3D) | $O(h)$ (chiều cao cây) |

---

## 4. Cấu trúc thư mục

```text
lab04-naming/
├── main.py                         # Điểm khởi chạy: giao diện Frontend (mặc định), --cli hoặc --demo
├── web_app.py                      # Máy chủ HTTP cục bộ & REST API kết nối giao diện frontend
├── frontend/                       # Giao diện web trực quan (HTML/CSS/JS + 5 sơ đồ SVG)
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── models.py                       # Định nghĩa lớp Car, NetworkNode, DirectoryNode, LookupResult
├── network_system.py               # Hệ thống quản lý ô tô & 5 phương pháp tìm kiếm
├── simulation.py                   # Kịch bản mô phỏng Yêu cầu 3, in truy vết & bảng so sánh
├── tests/
│   └── test_naming_system.py       # Bộ kiểm thử đơn vị (6/6 test PASS)
├── slides/
│   └── Lab04_Dinh_Danh_Slides.pptx # Slide báo cáo thực nghiệm & so sánh (12 trang)
├── dist/
│   └── Lab04_DinhDanh.exe          # Ứng dụng EXE độc lập có sẵn giao diện Frontend (~4.28 MB)
├── Lab04_DinhDanh.spec             # Cấu hình PyInstaller tối ưu dung lượng EXE
├── .gitignore
└── README.md
```

---

## 5. Hướng dẫn chạy chương trình

Yêu cầu: **Python 3.9+** (chương trình chính chỉ dùng thư viện chuẩn của Python; riêng script tái tạo slide dùng thêm `python-pptx`).

```bash
# 1. Mở giao diện Frontend trực quan (tự mở cửa sổ ứng dụng)
python main.py

# 2. Chạy tự động toàn bộ kịch bản Yêu cầu 3 & in bảng so sánh trên console
python main.py --demo

# 3. Mở menu dòng lệnh CLI tương tác (Yêu cầu 1, 2, 3)
python main.py --cli

# 4. Chạy bộ kiểm thử đơn vị
python -m unittest discover -s tests -v

# 5. Chạy trực tiếp file EXE (không cần cài Python) hoặc build lại EXE
.\dist\Lab04_DinhDanh.exe           # Mở giao diện Frontend trực quan
.\dist\Lab04_DinhDanh.exe --cli     # Mở menu CLI tương tác
.\dist\Lab04_DinhDanh.exe --demo    # Chạy tự động Yêu cầu 3 trên console
python -m PyInstaller --clean --noconfirm Lab04_DinhDanh.spec
```

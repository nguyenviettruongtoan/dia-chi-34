# dia-chi-34

**Đổi địa chỉ Việt Nam cũ sang 34 tỉnh thành, kể cả khi viết tắt, sai chính tả hoặc thiếu quận/huyện. Khi không đủ thông tin, chương trình đưa ra các khả năng thay vì đoán.**

Từ tháng 7/2025, Việt Nam còn 34 tỉnh thành và bỏ cấp huyện. Danh sách khách hàng, hồ sơ, đơn hàng cũ phải đổi theo. Có hai chỗ khó: địa chỉ thật thường viết lộn xộn, và 471 trong 10.040 đơn vị cũ bị tách cho nhiều nơi, nên chỉ biết tên phường thì chưa đủ để biết địa chỉ mới.

![Một xã cũ bị tách thành hai nơi](docs/images/app.png)

## Kết quả

Đo trên 2.800 địa chỉ **được tạo tự động** từ các đơn vị không dùng để huấn luyện, mỗi kiểu 400 địa chỉ. Ba cột đầu là tỷ lệ lựa chọn đầu tiên đúng:

| Kiểu địa chỉ | vietnamadminunits 1.0.4 | vietnam-address-kit 1.2.2 | dia-chi-34 | Danh sách có đủ đáp án | Báo "Chắc chắn" nhưng sai |
|---|---:|---:|---:|---:|---:|
| Sạch | 100,0% | 95,8% | 100,0% | 100,0% | 0,0% |
| Không dấu | 99,8% | 95,0% | 100,0% | 100,0% | 0,0% |
| Viết tắt | 99,5% | 94,2% | 100,0% | 100,0% | 0,0% |
| Sai chính tả | 26,2% | 85,8% | 98,8% | 99,5% | 0,5% |
| Thiếu quận/huyện | 0,0% | 49,2% | 96,0% | 99,2% | 0,5% |
| Trộn nhiều lỗi | 49,0% | 76,5% | 96,0% | 99,0% | 0,5% |
| Lỗi gõ Telex | 1,5% | 8,2% | 99,8% | 100,0% | 0,0% |

- Trong 2.538 địa chỉ được báo "Chắc chắn", có 6 địa chỉ sai.
- 117 trong 118 địa chỉ thuộc đơn vị bị tách được yêu cầu kiểm tra thêm.
- Với địa chỉ viết đúng, `vietnamadminunits` đã đủ tốt. `vietnam-address-kit` hiếm khi trả lời sai (tối đa 0,25% mỗi kiểu), nhưng bỏ trống nhiều hơn.

Với `vietnamadminunits`, "đúng" là nhận ra đúng đơn vị cũ; thư viện này yêu cầu có quận/huyện nên không đọc được kiểu "Thiếu quận/huyện". Với hai công cụ còn lại, "đúng" là phường mới nằm trong các nơi nhận đơn vị cũ. Dữ liệu từng dòng: [benchmark.csv](results/benchmark.csv). Chi tiết: [báo cáo Word](docs/bao-cao.docx).

## Chạy thử

Cần Python 3.10 trở lên. Mô hình và danh mục có sẵn trong repo.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m dia_chi_34 serve       # mở http://127.0.0.1:5000
```

Hoặc dùng dòng lệnh:

```bash
python -m dia_chi_34 convert "12 ng trai p ben thnah q1 hcm"
python -m dia_chi_34 batch examples/addresses.csv ket-qua.csv
```

```text
Cần chọn
   71.0%  Phường Bến Thành, Thành phố Hồ Chí Minh  (từ Phường Bến Thành, Quận 1, Thành phố Hồ Chí Minh)
   28.0%  Phường Sài Gòn, Thành phố Hồ Chí Minh  (từ Phường Bến Nghé, Quận 1, Thành phố Hồ Chí Minh)
```

Khi xử lý danh sách trên web, các dòng cần kiểm tra được đưa lên đầu để chọn, rồi tải kết quả về:

![Xử lý danh sách](docs/images/batch.png)

Chạy test và làm lại thí nghiệm (khoảng 2 phút trên máy 2 CPU):

```bash
pip install -r requirements-dev.txt
python -m pytest
python -m dia_chi_34 study
python -m dia_chi_34 report
```

Số liệu của `vietnam-address-kit` cần Node.js; lệnh nằm ở đầu file [benchmarks/address_kit.mjs](benchmarks/address_kit.mjs).

## Cách hoạt động

```mermaid
flowchart LR
  A[Địa chỉ cũ] --> B[Chuẩn hoá: dấu, viết tắt, Telex]
  B --> C[Tìm tối đa 80 đơn vị cũ gần giống]
  C --> D[Mô hình logit xếp hạng]
  D --> E[Giữ các khả năng vượt ngưỡng]
  E --> F[Bảng đổi cũ sang mới]
  F --> G{Còn một nơi?}
  G -->|Có| H[Chắc chắn]
  G -->|Không| I[Cần chọn]
```

- Mô hình chỉ có 18 hệ số, đọc được trong [model.json](dia_chi_34/data/model.json).
- Ngưỡng giữ lại khả năng được hiệu chỉnh trên tập riêng theo [dự đoán bảo giác](https://arxiv.org/abs/2107.07511), chỉ dùng các địa chỉ không khớp hoàn toàn.
- Một đơn vị cũ bị tách luôn cho ra mọi nơi nhận nó.

| Module | Nhiệm vụ |
|---|---|
| `text.py`, `gazetteer.py` | Chuẩn hoá chữ, danh mục đơn vị |
| `match.py` | Tìm ứng viên và tính đặc trưng |
| `model.py` | Xếp hạng, ngưỡng, đổi địa chỉ |
| `noise.py`, `study.py`, `report.py` | Tạo địa chỉ lỗi, thí nghiệm, báo cáo |
| `batch.py`, `web.py` | Xử lý CSV và giao diện web |
| `build_data.py` | Tạo lại danh mục từ `vietnamadminunits` |

## So với dự án tương tự

| Dự án | Điểm mạnh | Khác biệt của dự án này |
|---|---|---|
| [vietnamadminunits](https://github.com/tranngocminhhieu/vietnamadminunits) | Bộ dữ liệu đầy đủ, giữ tên đường, dùng toạ độ | Chịu được lỗi chính tả; không tự chọn khi phường bị tách |
| [vietnam-address-kit](https://github.com/zindont/vietnam-address-kit) | Có điểm tin cậy, cập nhật thay đổi năm 2026 | Đọc được nhiều kiểu lỗi hơn trong thử nghiệm trên; ngưỡng được hiệu chỉnh từ dữ liệu |
| [vn-address-normalizer](https://github.com/qosu/vn-address-normalizer) | Transformer 26 triệu tham số | 18 hệ số, không cần tải mô hình; trả về nhiều khả năng (chưa so trực tiếp) |
| [address-converter](https://github.com/trng28/address-converter) | Đã chạy trên 79.931 địa chỉ thật | Tập trung vào địa chỉ lỗi và không rõ ràng (chưa so trực tiếp) |

## Hạn chế

- Địa chỉ thử nghiệm do chính dự án tạo ra, nên có thể dễ hơn địa chỉ thật. Luật sửa Telex được viết cho đúng kiểu lỗi được tạo. Chưa đánh giá trên địa chỉ thật.
- Danh mục cũng là nguồn đáp án, nên lỗi trong danh mục không được phát hiện. Chưa có các thay đổi của năm 2026.
- Kết quả chỉ gồm phường/xã và tỉnh. Tên đường, số nhà không được giữ lại và không dùng để chọn giữa các phần của một phường bị tách.
- Không dùng kết quả làm căn cứ pháp lý.

## Nguồn và giấy phép

- Mã nguồn: [MIT](LICENSE).
- `units.csv.gz` và `mapping.csv.gz` lấy từ [vietnamadminunits](https://github.com/tranngocminhhieu/vietnamadminunits) của Trần Ngọc Minh Hiếu, giấy phép MIT. Xem [NOTICE](NOTICE). Mã xử lý được viết riêng.
- Thư viện: NumPy, pandas, SciPy, RapidFuzz, Flask, Matplotlib, python-docx.

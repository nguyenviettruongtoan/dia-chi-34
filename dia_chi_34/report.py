"""Word report and figure. All numbers are read from results/."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

from .noise import KINDS, LABELS


def percent(value: float) -> str:
    return f"{100 * value:.1f}%".replace(".", ",")


def summary(results: Path) -> dict:
    metrics = json.loads((results / "metrics.json").read_text())
    kit = json.loads((results / "address_kit.json").read_text())
    rows = pd.read_csv(results / "benchmark.csv", dtype=str, keep_default_na=False)
    truth, answers = rows.new_codes.str.split("|"), rows.answer_codes.str.split("|")
    rows["first"] = [a[0] in t for a, t in zip(answers, truth)]
    certain, split = rows.status == "chac_chan", truth.str.len() > 1
    wrong = certain & (rows.answer_codes != rows.new_codes)
    return {"metrics": metrics, "kit": kit, "first": rows.groupby("kind")["first"].mean(), "rows": len(rows),
            "certain": int(certain.sum()), "wrong": int(wrong.sum()), "split": int(split.sum()),
            "split_flagged": int((split & ~certain).sum()),
            "listed": sum(set(t) <= set(a) for a, t in zip(answers, truth)) / len(rows)}


def figure(data: dict, path: Path) -> None:
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(10, 4.4))
    series = (("vietnamadminunits 1.0.4", [data["metrics"]["kinds"][k]["library"] for k in KINDS], "#a3adb8"),
              ("vietnam-address-kit 1.2.2", [data["kit"][k]["correct"] for k in KINDS], "#e0a100"),
              ("dia-chi-34", [data["first"][k] for k in KINDS], "#12355b"))
    for i, (label, values, color) in enumerate(series):
        ax.bar([x + 0.27 * (i - 1) for x in range(len(KINDS))], [100 * v for v in values], 0.25, label=label, color=color)
    ax.set_xticks(range(len(KINDS)), [LABELS[k] for k in KINDS], fontsize=9)
    ax.set(ylabel="Lựa chọn đầu tiên đúng (%)", ylim=(0, 100))
    ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def table(doc, header, rows):
    grid = doc.add_table(rows=1, cols=len(header), style="Light Grid Accent 1")
    for cell, text in zip(grid.rows[0].cells, header):
        cell.text = text
    for row in rows:
        for cell, text in zip(grid.add_row().cells, row):
            cell.text = text
    for row in grid.rows:
        for i, cell in enumerate(row.cells):
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(9.5)
            if i:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()


def build(results: Path, output: Path) -> Path:
    data = summary(Path(results))
    metrics, kinds = data["metrics"], data["metrics"]["kinds"]
    output = Path(output)
    figure(data, output / "images/results.png")
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2.3)
    doc.styles["Normal"].font.name, doc.styles["Normal"].font.size = "Liberation Serif", Pt(12)
    say = doc.add_paragraph
    point = lambda text: doc.add_paragraph(text, style="List Bullet")
    count = lambda n: f"{n:,}".replace(",", ".")

    doc.add_heading("Đổi địa chỉ Việt Nam sang 34 tỉnh thành khi địa chỉ có lỗi và không rõ ràng", 0)
    say("Báo cáo kỹ thuật của dự án dia-chi-34")
    doc.add_heading("Tóm tắt", 1)
    say(f"Từ tháng 7/2025, Việt Nam còn 34 tỉnh thành và bỏ cấp huyện. Dữ liệu cũ phải đổi sang phường, xã mới, nhưng địa chỉ thường viết tắt, "
        f"thiếu dấu hoặc sai chính tả. Ngoài ra, {metrics['split_units']} trong {count(metrics['units'])} đơn vị cũ bị tách cho nhiều nơi, nên chỉ có "
        "tên phường thì không thể biết chắc địa chỉ mới.")
    say(f"Dự án xếp hạng các đơn vị cũ có thể khớp, rồi trả về mọi khả năng còn hợp lý. Trên {count(data['rows'])} địa chỉ thử nghiệm được tạo tự động, "
        f"danh sách trả về chứa đủ đáp án trong {percent(data['listed'])} trường hợp. Trong {count(data['certain'])} địa chỉ được báo “Chắc chắn”, có {data['wrong']} địa chỉ sai.")
    doc.add_heading("1. Công trình liên quan", 1)
    say("vietnamadminunits (Python) đổi địa chỉ khi tên viết đúng, và chọn một phường mới mặc định hoặc gần nhất khi phường cũ bị tách. "
        "vietnam-address-kit (TypeScript) xử lý được một phần lỗi chính tả, có điểm tin cậy và cập nhật các thay đổi năm 2026. "
        "vn-address-normalizer dùng mạng Transformer 26 triệu tham số. Dự án này dùng mô hình 18 hệ số, và tập trung vào việc nói rõ khi nào không đủ thông tin.")
    doc.add_heading("2. Phương pháp", 1)
    point("Chuẩn hoá: bỏ dấu, mở rộng chữ viết tắt, sửa chữ gõ Telex khi quên bật bộ gõ.")
    point("Tìm ứng viên: so mọi cụm tối đa 5 từ với tên phường, quận, tỉnh bằng độ giống chuỗi, rồi giữ tối đa 80 đơn vị.")
    point("Xếp hạng: mô hình logit có điều kiện với 18 đặc trưng, như tên có khớp hẳn, loại đơn vị có khớp, dấu có khớp, thứ tự và phần chữ còn thừa.")
    point("Chọn số khả năng: ngưỡng được hiệu chỉnh theo dự đoán bảo giác (conformal) trên tập riêng, chỉ dùng các địa chỉ không khớp hoàn toàn. "
          "Đơn vị nào có xác suất đủ gần đơn vị tốt nhất đều được giữ lại.")
    point("Đổi sang địa chỉ mới: một đơn vị cũ bị tách sẽ cho ra tất cả đơn vị mới của nó. Chương trình chỉ báo “Chắc chắn” khi còn đúng một đơn vị mới "
          "và xác suất từ 50% trở lên.")
    doc.add_heading("3. Thực nghiệm", 1)
    say("Đơn vị hành chính được chia 60% để huấn luyện, 20% để hiệu chỉnh và 20% để kiểm tra. Địa chỉ được tạo từ tên chuẩn bằng bảy kiểu viết. "
        f"Mỗi kiểu có {metrics['test_per_kind']} địa chỉ kiểm tra. Lỗi Telex không xuất hiện khi huấn luyện hay hiệu chỉnh, nhưng bước chuẩn hoá có luật riêng cho lỗi này. "
        "Số liệu dưới đây dùng một cách chia mới, chỉ chạy sau khi đã chốt phương pháp trên một cách chia khác.")
    doc.add_picture(str(output / "images/results.png"), width=Cm(16.2))
    say("Hình 1. Tỷ lệ lựa chọn đầu tiên đúng. Với vietnamadminunits, đúng nghĩa là nhận ra đúng đơn vị cũ. Với hai công cụ còn lại, đúng nghĩa là "
        "phường mới thuộc các đơn vị nhận phần đất của đơn vị cũ.")
    table(doc, ("Kiểu địa chỉ", "vietnam-adminunits", "vietnam-address-kit", "dia-chi-34", "Đủ đáp án", "Báo chắc chắn", "Chắc chắn nhưng sai"),
          [(LABELS[k], percent(kinds[k]["library"]), percent(data["kit"][k]["correct"]), percent(data["first"][k]),
            percent(kinds[k]["seen_target"]), percent(kinds[k]["single"]), percent(kinds[k]["single_wrong"])) for k in KINDS])
    say("Bảng 1. Ba cột đầu là tỷ lệ lựa chọn đầu tiên đúng. Ba cột sau chỉ nói về dia-chi-34.")
    say(f"Trong {data['split']} địa chỉ thuộc đơn vị bị tách, {data['split_flagged']} địa chỉ được yêu cầu kiểm tra thêm thay vì chọn thay người dùng. "
        "Khi địa chỉ viết đúng, vietnamadminunits đã đủ tốt. vietnam-address-kit ít khi trả lời sai, nhưng bỏ trống nhiều hơn khi địa chỉ thiếu quận, huyện hoặc trộn nhiều lỗi.")
    doc.add_heading("4. Hạn chế", 1)
    point("Địa chỉ kiểm tra được tạo tự động từ luật do dự án viết, nên có thể dễ hơn hoặc khác địa chỉ thật. Chưa có đánh giá trên địa chỉ thật đã gán nhãn.")
    point("Danh mục lấy từ vietnamadminunits 1.0.4 và cũng là nguồn đáp án. Nếu danh mục sai thì kết quả cũng sai. Các thay đổi trong năm 2026 chưa được cập nhật.")
    point("Chương trình không dùng số nhà hay toạ độ để chọn giữa các phần của một phường bị tách, và không giữ lại tên đường trong kết quả.")
    point("Xác suất của phường bị tách được chia đều vì không có thông tin về phần nào đông dân hơn.")
    point("Không dùng kết quả làm căn cứ pháp lý.")
    doc.add_heading("5. Tài liệu tham khảo", 1)
    for text in ("vietnamadminunits. https://github.com/tranngocminhhieu/vietnamadminunits",
                 "vietnam-address-kit. https://github.com/zindont/vietnam-address-kit",
                 "vn-address-normalizer. https://github.com/qosu/vn-address-normalizer",
                 "address-converter. https://github.com/trng28/address-converter",
                 "McFadden D. Conditional logit analysis of qualitative choice behavior. 1974.",
                 "Angelopoulos A, Bates S. A gentle introduction to conformal prediction. https://arxiv.org/abs/2107.07511"):
        doc.add_paragraph(text, style="List Number")
    path = output / "bao-cao.docx"
    doc.save(path)
    return path

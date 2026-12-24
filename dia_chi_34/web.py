"""Local web app. Addresses stay in memory and are never written to disk."""
from __future__ import annotations

from flask import Flask, render_template, request

from .batch import STATUS, convert_table, read_table
from .model import Converter


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
    converter = Converter()

    @app.get("/")
    def home():
        text = request.args.get("q", "").strip()
        result = error = None
        if text:
            try:
                result = converter.convert(text)
            except ValueError as problem:
                error = str(problem)
        return render_template("index.html", text=text, result=result, error=error, status=STATUS)

    @app.post("/batch")
    def batch():
        try:
            upload = request.files.get("file")
            if not upload:
                raise ValueError("Chưa chọn file")
            rows = convert_table(converter, read_table(upload.read()), request.form.get("column", "").strip() or "dia_chi")
        except ValueError as problem:
            return render_template("index.html", text="", result=None, error=str(problem), status=STATUS), 400
        order = {"can_chon": 0, "khong_ro": 1, "chac_chan": 2}
        rows.sort(key=lambda r: order[r["status"]])
        return render_template("batch.html", rows=rows, status=STATUS,
                               counts={k: sum(r["status"] == k for r in rows) for k in STATUS})

    return app

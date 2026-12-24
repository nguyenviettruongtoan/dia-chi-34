"""Command line: python -m dia_chi_34 {convert,batch,serve,study,report}."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="dia_chi_34")
    commands = parser.add_subparsers(dest="command", required=True)
    convert = commands.add_parser("convert", help="convert one address")
    convert.add_argument("address")
    batch = commands.add_parser("batch", help="convert a CSV file")
    batch.add_argument("input", type=Path)
    batch.add_argument("output", type=Path)
    batch.add_argument("--column", default="dia_chi")
    serve = commands.add_parser("serve", help="open the web app on localhost")
    serve.add_argument("--port", type=int, default=5000)
    study = commands.add_parser("study", help="train, calibrate and evaluate")
    study.add_argument("--output", type=Path, default=Path("results"))
    commands.add_parser("report", help="draw the figure and write the Word report")
    args = parser.parse_args(argv)
    try:
        if args.command == "convert":
            from .batch import STATUS
            from .model import Converter
            result = Converter().convert(args.address)
            print(STATUS[result.status])
            for c in result.choices:
                print(f"  {100 * c['probability']:5.1f}%  {c['ward']}, {c['province']}  (từ {'; '.join(c['from'])})")
        elif args.command == "batch":
            from .batch import STATUS, convert_table, read_table, to_frame
            from .model import Converter
            if args.input.resolve() == args.output.resolve():
                raise ValueError("File kết quả phải khác file gốc")
            rows = convert_table(Converter(), read_table(args.input.read_bytes()), args.column)
            to_frame(rows).to_csv(args.output, index=False, encoding="utf-8-sig")
            print(", ".join(f"{label}: {sum(r['status'] == key for r in rows)}" for key, label in STATUS.items()))
        elif args.command == "serve":
            from .web import create_app
            create_app().run(host="127.0.0.1", port=args.port)
        elif args.command == "study":
            from .study import run
            run(args.output)
        else:
            from .report import build
            print(build(Path("results"), Path("docs")))
    except (ValueError, OSError) as error:
        print(f"Lỗi: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

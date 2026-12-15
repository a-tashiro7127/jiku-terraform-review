"""コマンドラインの入口。

入力の内容は、標準出力にも標準エラー出力にも、例外のメッセージにも出さない。
想定外の例外はここで受け止め、例外の種類だけを表示する。
"""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .analyzer import analyze
from .loader import PlanError, load_plan
from .report import render_ai_json, render_markdown

EXIT_OK = 0
EXIT_INPUT_ERROR = 2
EXIT_OUTPUT_ERROR = 3
EXIT_INTERNAL_ERROR = 4


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jiku-tfreview",
        description=(
            "terraform show -json の出力を読み、重要な変更を日本語のレポートにまとめる。"
            "Terraform の実行、AWS への接続、ネットワーク通信は行わない。"
        ),
    )
    parser.add_argument("plan", help="plan JSON のパス(terraform show -json の出力)")
    parser.add_argument("-o", "--output", help="人向けレポート(Markdown)の出力先。省略時は標準出力")
    parser.add_argument(
        "--ai-output",
        help="AI 連携用の出力(JSON)の出力先。リソース名や値を含まない。指定したときだけ作る",
    )
    parser.add_argument("--force", action="store_true", help="出力先のファイルが既にあるときに上書きする")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


class OutputError(Exception):
    """出力先に問題があるときの例外。メッセージは固定の文言だけを持つ。"""


def _same_file(first: str, second: str) -> bool:
    try:
        return os.path.samefile(first, second)
    except OSError:
        return os.path.realpath(first) == os.path.realpath(second)


def _check_output_paths(plan: str, outputs: list[str]) -> None:
    """出力先は引数だけで決まる。入力ファイルや、もう一方の出力先と同じ場所には書かない。"""
    for path in outputs:
        if _same_file(path, plan):
            raise OutputError("出力先が入力ファイルと同じである。別のパスを指定する。")
    if len(outputs) == 2 and _same_file(outputs[0], outputs[1]):
        raise OutputError("人向けレポートと AI 連携用の出力の出力先が同じである。別のパスを指定する。")


def _write(path: str, text: str, force: bool) -> None:
    """所有者だけが読み書きできる権限(0600)でファイルを作る。シンボリックリンクには書かない。"""
    flags = os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    flags |= os.O_TRUNC if force else os.O_EXCL
    try:
        descriptor = os.open(path, flags, 0o600)
    except FileExistsError:
        raise OutputError("出力先のファイルが既にある。上書きする場合は --force を付ける。") from None
    except OSError:
        raise OutputError(
            "出力先に書き込めない。パスと権限を確認する。シンボリックリンクには書き込まない。"
        ) from None
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        if hasattr(os, "fchmod"):
            os.fchmod(handle.fileno(), 0o600)
        handle.write(text)


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        _check_output_paths(args.plan, [p for p in (args.output, args.ai_output) if p])
        analysis = analyze(load_plan(args.plan))
        markdown = render_markdown(analysis)
        if args.ai_output:
            _write(args.ai_output, render_ai_json(analysis), args.force)
        if args.output:
            _write(args.output, markdown, args.force)
        else:
            sys.stdout.write(markdown)
    except PlanError as error:
        sys.stderr.write(f"エラー: {error}\n")
        return EXIT_INPUT_ERROR
    except OutputError as error:
        sys.stderr.write(f"エラー: {error}\n")
        return EXIT_OUTPUT_ERROR
    except OSError:
        sys.stderr.write("エラー: 出力ファイルに書き込めない。出力先のパスを確認する。\n")
        return EXIT_OUTPUT_ERROR
    except Exception as error:  # noqa: BLE001 入力の内容を出さないため、種類だけを表示する
        sys.stderr.write(
            f"エラー: 処理中に想定外の問題が起きた(種類: {type(error).__name__})。"
            "入力の内容は表示しない。\n"
        )
        return EXIT_INTERNAL_ERROR
    return EXIT_OK

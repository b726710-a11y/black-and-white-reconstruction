"""Public command line interface. No compiler, Qt or game installation required."""

import argparse
import json
import sys

from . import packages


def _output(p):
    p.add_argument("-o", "--output", required=True, help="new directory or ZIP, never overwritten")


def _edit(p, creating=False):
    p.add_argument("--id", dest="package_id", required=creating, help="stable lowercase dotted ID")
    p.add_argument("--author", required=creating)
    p.add_argument("--license", required=creating, help="rights declared by the creator")
    p.add_argument("--step", type=int, help="counter increment, 1..1000")
    geometry = p.add_mutually_exclusive_group()
    geometry.add_argument("--height", type=int, help="generate an original triangle of height 1..1000")
    geometry.add_argument("--model", help="import a supported self-contained .gltf file")


def _parser():
    parser = argparse.ArgumentParser(prog="python3 -m sdk", description="Offline data package SDK v1")
    commands = parser.add_subparsers(dest="action", required=True)
    markers = commands.add_parser("marker-x", help="read stored X coordinates from an original TSV")
    markers.add_argument("source")
    markers.add_argument("identifiers", nargs="+", type=int, metavar="ID")
    markers.add_argument("--profile", choices=packages.PROFILES, required=True)
    markers.add_argument("--reader", help="explicit path to a trusted local chl-engine build")
    create = commands.add_parser("create", help="create a counter package or a patch")
    _edit(create, creating=True)
    create.add_argument("--patch", help="extend this provider and optionally patch specific fields")
    create.add_argument("--reward", type=int, help="add a reward rule with an amount of 1..100")
    create.add_argument("--image", help="stage a supported .png")
    create.add_argument("--audio", help="stage a supported .wav")
    create.add_argument("--translations", help="stage one plain-text locale .json")
    _output(create)
    layer = commands.add_parser("create-terrain", help="create a data-only altitude layer or patch")
    layer.add_argument("--id", dest="package_id", required=True)
    layer.add_argument("--author", required=True)
    layer.add_argument("--license", required=True)
    layer.add_argument("--patch", help="existing terrain layer provider")
    layer.add_argument("--profile", choices=packages.PROFILES, help="restrict to one edition")
    layer.add_argument("--collect", type=int, choices=range(4), default=0,
                       help="distinct targets for --profile bw120 (0 omits the objective)")
    layer.add_argument("--beacon", action="append", default=[], metavar="x160_z320",
                       help="place one BW beacon on a dry grid point")
    layer.add_argument("--set", dest="fields", action="append", default=[], metavar="x160_z320=50",
                       help="absolute grid key and altitude byte, repeat for more coordinates")
    _output(layer)
    for action, help_text in (
        ("validate", "check one directory or ZIP"),
        ("duplicate", "edit a directory or ZIP on a new copy"),
        ("pack", "create a reproducible ZIP"),
        ("install", "copy a directory or ZIP to a new local directory"),
    ):
        p = commands.add_parser(action, help=help_text)
        p.add_argument("source")
        if action != "validate":
            _output(p)
        if action == "duplicate":
            _edit(p)
            p.add_argument("--version")
            p.add_argument("--state-version", type=int)
            p.add_argument("--amount", type=int, help="reward increment, 1..100")
    for action, help_text in (("preview", "inspect final values, history and dependencies"),
                              ("export", "stage the runtime for an explicit list of active packages")):
        p = commands.add_parser(action, help=help_text)
        p.add_argument("paths", nargs="+", help="package directories or ZIP files")
        p.add_argument("--profile", choices=packages.PROFILES, required=True)
        p.add_argument("--choose", action="append", default=[], metavar="OBJECT.FIELD=PACKAGE")
        if action == "export":
            _output(p)
        else:
            p.add_argument("--inspect", help="show the trace of one object")
    commands.add_parser("editor", help="open the optional PySide6 creator interface")
    return parser


def main():
    parser = _parser()
    args = vars(parser.parse_args())
    action = args.pop("action")
    if "output" in args:
        args["dest"] = args.pop("output")
    try:
        if action == "editor":
            try:
                from .editor import run
            except ImportError as exc:
                raise packages.PackageError(f"optional editor requires PySide6 ({exc})") from exc
            return run()
        if action == "marker-x":
            from .markers import read
            result = read(**args)
        elif action == "create-terrain":
            from .terrain import coordinate

            if len(args["beacon"]) > 1:
                raise packages.PackageError("create-terrain accepts only one --beacon")
            args["beacon"] = next(iter(args["beacon"]), None)
            if not args["fields"] and args["beacon"] is None:
                raise packages.PackageError("create-terrain requires --set or --beacon")
            values = {}
            for entry in args["fields"]:
                name, separator, value = entry.partition("=")
                if not separator or name in values or not value.isascii() or not value.isdecimal():
                    raise packages.PackageError(f"expected a unique xX_zZ=BYTE entry, got {entry!r}")
                values[name] = int(value)
            # New manifests use the editor's numeric (X, Z) order. Never reorder an existing ZIP.
            args["fields"] = {key: values[key] for key in sorted(values, key=coordinate)}
            result = packages.create_terrain(**args)
        elif action in ("preview", "export"):
            decisions = {}
            for entry in args.pop("choose"):
                key, sep, value = entry.partition("=")
                if not sep or not key or not value or key in decisions:
                    raise packages.PackageError(f"expected a unique OBJECT.FIELD=PACKAGE, got {entry!r}")
                decisions[key] = value
            inspect = args.pop("inspect", None)
            operation = packages.resolve if action == "preview" else packages.export_runtime
            result = operation(**args, choices=decisions)
            if inspect:
                if inspect not in result["trace"]:
                    raise packages.PackageError(f"unknown object {inspect!r}")
                result = result["trace"][inspect]
        else:
            operation = {"validate": packages.validate, "create": packages.create, "duplicate": packages.duplicate,
                         "pack": packages.pack, "install": packages.install}[action]
            result = operation(**args)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (ValueError, OSError) as exc:
        print(f"SDK: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

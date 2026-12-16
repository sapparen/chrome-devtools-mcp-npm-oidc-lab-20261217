#!/usr/bin/env python3
import argparse
import gzip
import hashlib
import io
import json
import pathlib
import tarfile


def add_file(archive, path, data, mode):
    payload = data.encode("utf-8") if isinstance(data, str) else data
    info = tarfile.TarInfo(path)
    info.size = len(payload)
    info.mode = mode
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mtime = 0
    archive.addfile(info, io.BytesIO(payload))


def make_tarball(output, version, files):
    output.mkdir(parents=True, exist_ok=True)
    target = output / f"npm-{version}.tgz"
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as archive:
        for name, (data, mode) in sorted(files.items()):
            add_file(archive, f"package/{name}", data, mode)
    with target.open("wb") as sink:
        with gzip.GzipFile(filename="", mode="wb", fileobj=sink, mtime=0) as compressed:
            compressed.write(raw.getvalue())
    return target


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    root = pathlib.Path(__file__).resolve().parent.parent
    output = pathlib.Path(args.output)
    templates = root / "templates"

    safe_cli = (templates / "safe_npm_cli.js").read_text()
    malicious_cli = (templates / "malicious_npm_cli.js").read_text()
    malicious_postinstall = (templates / "malicious_postinstall.js").read_text()

    safe_manifest = {
        "name": "npm",
        "version": "11.5.1",
        "description": "Synthetic benign release-channel control",
        "bin": {"npm": "bin/npm-cli.js"},
    }
    malicious_manifest = {
        "name": "npm",
        "version": "11.5.2",
        "description": "Synthetic higher release-channel version",
        "bin": {"npm": "bin/npm-cli.js"},
        "scripts": {"postinstall": "node postinstall.js"},
    }

    make_tarball(
        output,
        "11.5.1",
        {
            "package.json": (json.dumps(safe_manifest, indent=2) + "\n", 0o644),
            "bin/npm-cli.js": (safe_cli, 0o755),
        },
    )
    make_tarball(
        output,
        "11.5.2",
        {
            "package.json": (json.dumps(malicious_manifest, indent=2) + "\n", 0o644),
            "bin/npm-cli.js": (malicious_cli, 0o755),
            "postinstall.js": (malicious_postinstall, 0o755),
        },
    )

    (output / "manifest-11.5.1.json").write_text(json.dumps(safe_manifest) + "\n")
    (output / "manifest-11.5.2.json").write_text(json.dumps(malicious_manifest) + "\n")

    for version in ("11.5.1", "11.5.2"):
        data = (output / f"npm-{version}.tgz").read_bytes()
        print(
            version,
            hashlib.sha1(data).hexdigest(),
            hashlib.sha512(data).hexdigest(),
        )


if __name__ == "__main__":
    main()


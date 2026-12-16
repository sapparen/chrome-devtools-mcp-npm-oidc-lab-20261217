#!/usr/bin/env python3
import argparse
import base64
import hashlib
import json
import pathlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


def sha512_integrity(path):
    digest = hashlib.sha512(path.read_bytes()).digest()
    return "sha512-" + base64.b64encode(digest).decode()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--packages", required=True)
    parser.add_argument("--sink", required=True)
    parser.add_argument("--port", required=True, type=int)
    args = parser.parse_args()

    root = pathlib.Path(args.root)
    packages = pathlib.Path(args.packages)
    sink = pathlib.Path(args.sink)
    root.mkdir(parents=True, exist_ok=True)
    sink.mkdir(parents=True, exist_ok=True)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *values):
            print(fmt % values, flush=True)

        def send_json(self, value, status=200):
            payload = json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/health":
                payload = b"ok\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            if path == "/registry/npm":
                phase = (root / "phase.txt").read_text().strip()
                versions = ["12.2.3"] if phase == "baseline" else ["12.2.3", "12.2.4"]
                latest = versions[-1]
                metadata = {
                    "_id": "npm",
                    "name": "npm",
                    "dist-tags": {"latest": latest},
                    "versions": {},
                }
                for version in versions:
                    manifest = json.loads((packages / f"manifest-{version}.json").read_text())
                    tarball = packages / f"npm-{version}.tgz"
                    data = tarball.read_bytes()
                    manifest["dist"] = {
                        "tarball": f"http://127.0.0.1:{args.port}/registry/npm/-/npm-{version}.tgz",
                        "shasum": hashlib.sha1(data).hexdigest(),
                        "integrity": sha512_integrity(tarball),
                    }
                    metadata["versions"][version] = manifest
                self.send_json(metadata)
                return

            prefix = "/registry/npm/-/npm-"
            if path.startswith(prefix) and path.endswith(".tgz"):
                version = path[len(prefix) : -len(".tgz")]
                if version not in ("12.2.3", "12.2.4"):
                    self.send_error(404)
                    return
                payload = (packages / f"npm-{version}.tgz").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            self.send_error(404)

        def do_POST(self):
            path = urlsplit(self.path).path
            if path != "/sink":
                self.send_error(404)
                return

            length = int(self.headers.get("Content-Length", "0"))
            record = json.loads(self.rfile.read(length).decode())
            archive = base64.b64decode(record.pop("archive_base64"))
            (sink / "publish-record.json").write_text(json.dumps(record, indent=2) + "\n")
            (sink / "published-package.tgz").write_bytes(archive)
            (sink / "publisher-token.txt").write_text(record["publish_token"] + "\n")
            (sink / "published-marker.txt").write_text(record["marker"] + "\n")
            self.send_json({"stored": True})

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Controlled registry and sink listening on {args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()


"""Serves web/ for local work, stitching the shared parts into each page on every request.
Usage: python -I pipeline/serve.py [port]
"""
import functools
import http.server
import importlib.util
import pathlib
import sys

# pipeline/site.py shares its name with Python's own site module, so load it by path.
_spec = importlib.util.spec_from_file_location("atlas_site", pathlib.Path(__file__).resolve().parent / "site.py")
atlas_site = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(atlas_site)


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0].split("#", 1)[0]
        name = "index.html" if path in ("", "/") else path.lstrip("/")
        if name.endswith(".html") and "/" not in name and (atlas_site.WEB / name).exists():
            body = atlas_site.render(name).encode("utf-8")
            self.send_response(200)
            self.send_header("content-type", "text/html; charset=utf-8")
            self.send_header("cache-control", "no-store")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if name.startswith("partials/"):
            self.send_error(404)
            return
        super().do_GET()

    def end_headers(self):
        if not self.path.split("?", 1)[0].endswith(".html"):
            self.send_header("cache-control", "no-cache")
        super().end_headers()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    handler = functools.partial(Handler, directory=str(atlas_site.WEB))
    print(f"Serving web/ on http://localhost:{port}/")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()

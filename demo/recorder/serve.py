"""Static server for the simulated-call page, plus POST /upload?name=X to save the recording."""
import http.server, sys, urllib.parse, os

ROOT = sys.argv[1]


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def do_POST(self):
        name = os.path.basename(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)["name"][0])
        with open(os.path.join(ROOT, "out_" + name), "wb") as f:
            f.write(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(204); self.end_headers()


http.server.ThreadingHTTPServer(("127.0.0.1", 8090), H).serve_forever()

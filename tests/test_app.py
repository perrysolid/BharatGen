import http.client
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from app import server


class FakePatram:
    precision = "test"

    def read(self, path, prompts, limits):
        return {"title": "Ramipril Tablets IP 5 mg", "text": "Ramipril IP 5 mg MRP Rs. 98.00 10 tablets", "seconds": {},
                "fields": json.dumps({"ingredients": [{"name": "Ramipril", "strength": "5", "unit": "mg"}], "form": "tablet",
                                      "mrp_rupees": "98.00", "tablets_in_pack": "10"})}


@pytest.fixture(params=[None, FakePatram()], ids=["no model", "model"])
def call(request):
    s = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(request.param, server.Examples()))
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def go(method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=10)
        c.request(method, path, body if isinstance(body, bytes) or body is None else json.dumps(body))
        r = c.getresponse()
        data = r.read()
        return r.status, json.loads(data) if r.getheader("Content-Type") == "application/json" else data
    go.model = request.param
    yield go
    s.shutdown()
    s.server_close()


def test_typed_medicine(call):
    code, d = call("POST", "/api/medicine", {"text": "Ramipril 5 mg tablets", "mrp": "98", "units": "10"})
    assert code == 200 and d["decision"] == "SAME" and d["twin"]["mrp"] == 10.32 and d["saving_percent"] == 89.5


def test_bad_input_is_explained(call):
    assert call("POST", "/api/medicine", {"text": "Ramipril tablets"})[0] == 400
    assert call("POST", "/api/medicine", {"text": "Ramipril 5 mg tablets", "mrp": "-3"})[0] == 400
    assert call("POST", "/api/medicine", b"[1]")[0] == 400
    assert call("POST", "/api/example", {"id": "../labels"})[0] == 400


def test_only_static_files_are_served(call):
    assert call("GET", "/")[0] == 200 and call("GET", "/style.css")[0] == 200
    assert call("GET", "/../server.py")[0] == 404 and call("GET", "/api/example/zzz")[0] == 404


def test_photo(call):
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (40, 40)).save(b, "PNG")
    code, d = call("POST", "/api/read?kind=medicine", b.getvalue())
    if call.model is None:
        assert code == 400 and "not running" in d["error"]
    else:
        assert code == 200 and d["decision"] == "SAME" and d["mrp"] == 98 and d["units"] == 10
        assert call("POST", "/api/read?kind=medicine", b"not a photo")[0] == 400


def test_compare_foods(call):
    v = dict(protein_g_per_100g=75, net_weight_g=1000)
    items = [dict(values={**v, "mrp_rupees": m}, ingredients="Whey Protein Concentrate") for m in (2250, 1500)]
    items.append(dict(values={**v, "mrp_rupees": 900, "protein_g_per_serving": 30, "serving_size_g": 33}, ingredients="Whey Protein Concentrate"))
    code, d = call("POST", "/api/compare", {"items": items})
    assert code == 200 and [x["index"] for x in d["groups"][0]["items"]] == [1, 0] and d["left_out"][0]["index"] == 2

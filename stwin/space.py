"""Read a photo with full-size Patram running in our Hugging Face Space, for computers without a GPU.

Set HF_TOKEN to a read token: the GPU time then counts against that account's daily allowance.
"""
import json
import os
import urllib.request

SPACE = "https://perrysolidd-s-twin.hf.space/gradio_api"
LABEL = {"medicine": "Medicine strip", "prescription": "Prescription", "food": "Protein or food label", "front": "Front of a food pack"}


class SpaceError(RuntimeError):
    pass


class PatramSpace:
    precision = "bf16 on Hugging Face"

    def __init__(self, url=SPACE, token=None):
        self.url, token = url, token or os.environ.get("HF_TOKEN")
        self.headers = {"Authorization": f"Bearer {token}"} if token else {}

    def _open(self, path, body=None, kind="application/json", timeout=60):
        return urllib.request.urlopen(urllib.request.Request(self.url + path, body, {**self.headers, "Content-Type": kind}), timeout=timeout)

    def read_kind(self, photo, kind):
        """photo: bytes. Returns the same dictionary as Patram.read."""
        return self._call(photo, "/call/read", [LABEL[kind]], 2)

    def read_word(self, photo):
        return self._call(photo, "/call/read_word", [], 0)

    def _call(self, photo, path, extra, answer):
        edge = "stwin-7f3a91c2"
        body = (f'--{edge}\r\nContent-Disposition: form-data; name="files"; filename="photo.jpg"\r\n'
                "Content-Type: application/octet-stream\r\n\r\n").encode() + photo + f"\r\n--{edge}--\r\n".encode()
        try:
            with self._open("/upload", body, f"multipart/form-data; boundary={edge}") as r:
                where = json.load(r)[0]
            ask = dict(data=[dict(path=where, meta={"_type": "gradio.FileData"}), *extra])
            with self._open(path, json.dumps(ask).encode()) as r:
                event = json.load(r)["event_id"]
            state = None
            with self._open(f"{path}/{event}", timeout=100) as r:
                for line in r:
                    line = line.decode().strip()
                    if line.startswith("event:"):
                        state = line[6:].strip()
                    elif line.startswith("data:") and state == "complete":
                        return json.loads(json.loads(line[5:])[answer])
                    elif line.startswith("data:") and state == "error":
                        raise SpaceError(line[5:].strip())
        except (OSError, ValueError, KeyError, IndexError) as e:
            raise SpaceError(repr(e))
        raise SpaceError("the answer never arrived")

"""End-to-end and gate tests for the ambient long-form engine. Synthetic, non-musical fixtures only; zero cost.

  python3 -m unittest -v tests.ambient_video.test_pipeline
"""
import http.server
import json
import shutil
import tempfile
import threading
import unittest
from pathlib import Path

from studio.modules.ambient_video import fixtures, pipeline, youtube
from studio.modules.ambient_video.ledger import ProductionLedger, sha256_file
from studio.modules.ambient_video.storage import LocalStore, StoreError

OPTS = {"x264_preset": "veryfast"}


def run(job, work, root, approvals=None, **kw):
    return pipeline.run(str(job), str(work), f"local:{root / 'store'}", str(root / "ledger.json"),
                        str(approvals) if approvals else None, options={**OPTS, **kw.pop("options", {})}, **kw)


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp(prefix="ambient-e2e-"))
        cls.job = Path(fixtures.make(cls.root / "fx", duration_s=75, track_s=30, slot="2099-01-01", job_id="e2e-1"))
        cls.work = cls.root / "work"
        cls.first = run(cls.job, cls.work, cls.root)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def test_01_runs_to_the_human_gate(self):
        s = self.first
        self.assertEqual(s["result"], "awaiting_human", s)
        by = {x["stage"]: x["status"] for x in s["stages"]}
        for st in ("intake", "brand", "ingest", "loop_verify", "assemble", "qa", "delivery", "rights", "storage"):
            self.assertEqual(by[st], "done", st)
        self.assertEqual(by["approval"], "waiting_approval")
        self.assertEqual(by["publish"], "blocked")
        qa = json.loads((self.work / "qa/qa-report.json").read_text())
        self.assertEqual(qa["result"], "pass")
        self.assertTrue((self.work / "qa/review-preview.mp4").stat().st_size > 0)

    def test_02_resume_skips_finished_stages(self):
        s = run(self.job, self.work, self.root)
        resumed = {x["stage"] for x in s["stages"] if x.get("resumed")}
        self.assertTrue({"intake", "brand", "ingest", "loop_verify", "assemble", "qa"} <= resumed, s)

    def test_03_approvals_bound_to_master_hash(self):
        digest = sha256_file(self.work / "assembly/master.mp4")
        appr = self.root / "approvals.json"
        appr.write_text(json.dumps([{"gate": g, "approver": "test", "at": "2099-01-01T00:00:00Z", "master_sha256": "0" * 64}
                                    for g in ("creative", "rights", "publish")]))
        s = run(self.job, self.work, self.root, approvals=appr)
        self.assertEqual(s["stages"][-1]["status"], "blocked")  # wrong hash → still blocked
        appr.write_text(json.dumps([{"gate": g, "approver": "test", "at": "2099-01-01T00:00:00Z", "master_sha256": digest}
                                    for g in ("creative", "rights", "publish")]))
        s = run(self.job, self.work, self.root, approvals=appr)
        last = s["stages"][-1]
        self.assertEqual(last["status"], "blocked")
        self.assertIn("dry run", " ".join(last.get("blockers", [])))  # gates open, but live publishing is off

    def test_04_duplicate_slot_and_content_refused(self):
        other = Path(fixtures.make(self.root / "fx2", duration_s=75, track_s=30, slot="2099-01-01", job_id="e2e-2"))
        s = run(other, self.root / "work2", self.root, until="intake")
        self.assertEqual(s["result"], "failed")
        self.assertIn("duplicate: slot 2099-01-01", s["stages"][0]["error"])

    def test_05_changed_original_is_rejected(self):
        d = Path(tempfile.mkdtemp(dir=self.root))
        jd = json.loads(self.job.read_text())
        shutil.copytree(self.job.parent / "sources", d / "sources")
        jd["job_id"], jd["slot_date"] = "e2e-tamper", "2099-02-02"
        (d / "job.json").write_text(json.dumps(jd))
        with open(d / "sources/bed-1.flac", "ab") as f:
            f.write(b"\0")
        s = run(d / "job.json", d / "work", self.root, until="intake")
        self.assertIn("sha256 mismatch", s["stages"][0]["error"])


class LoopGate(unittest.TestCase):
    def test_bad_seam_blocks_production(self):
        root = Path(tempfile.mkdtemp(prefix="ambient-seam-"))
        try:
            job = fixtures.make(root / "fx", duration_s=60, track_s=30, bad_seam=True, slot="2099-03-03", job_id="seam")
            s = run(job, root / "work", root, until="loop_verify")
            self.assertEqual(s["result"], "failed", s)
            self.assertEqual(s["stages"][-1]["stage"], "loop_verify")
        finally:
            shutil.rmtree(root, ignore_errors=True)


class StoreAndLedger(unittest.TestCase):
    def test_store_is_write_once(self):
        root = Path(tempfile.mkdtemp())
        a, b = root / "a.bin", root / "b.bin"
        a.write_bytes(b"one"); b.write_bytes(b"two")
        st = LocalStore(root / "s")
        self.assertEqual(st.put(a, "k/x.bin")["status"], "stored")
        self.assertEqual(st.put(a, "k/x.bin")["status"], "already_stored")
        with self.assertRaises(StoreError):
            st.put(b, "k/x.bin")
        self.assertEqual((root / "s/k/x.bin").read_bytes(), b"one")
        shutil.rmtree(root)

    def test_ledger_refuses_second_upload_of_same_master(self):
        root = Path(tempfile.mkdtemp())
        led = ProductionLedger(root / "l.json")
        led.record_upload("ab" * 32, {"video_id": "v1"})
        with self.assertRaises(RuntimeError):
            ProductionLedger(root / "l.json").record_upload("ab" * 32, {"video_id": "v2"})
        shutil.rmtree(root)


class FakeYouTube(http.server.BaseHTTPRequestHandler):
    """Local stand-in for the resumable upload protocol: accepts chunks, answers 308 with Range, fails one chunk once."""
    received = bytearray()
    failed_once = False

    def log_message(self, *a):
        pass

    def do_POST(self):
        if self.path.startswith("/token"):
            self._json(200, {"access_token": "t"})
        elif self.path.startswith("/upload"):
            n = int(self.headers["Content-Length"]); json.loads(self.rfile.read(n))
            self.send_response(200); self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/session"); self.end_headers()
        elif self.path.startswith("/thumb"):
            self.rfile.read(int(self.headers["Content-Length"])); self._json(200, {"ok": True})

    def do_PUT(self):
        cr = self.headers["Content-Range"]
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n) if n else b""
        total = int(cr.split("/")[1])
        if cr.startswith("bytes */"):
            return self._range(308)
        if not FakeYouTube.failed_once and len(FakeYouTube.received) > 0:
            FakeYouTube.failed_once = True
            return self._json(503, {"error": "transient"})
        start = int(cr.split(" ")[1].split("-")[0])
        if start == len(FakeYouTube.received):
            FakeYouTube.received += body
        if len(FakeYouTube.received) >= total:
            return self._json(201, {"id": "FAKE123", "status": {"privacyStatus": "private"}})
        self._range(308)

    def _range(self, code):
        self.send_response(code)
        if FakeYouTube.received:
            self.send_header("Range", f"bytes=0-{len(FakeYouTube.received) - 1}")
        self.send_header("Content-Length", "0"); self.end_headers()

    def _json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)


class Uploader(unittest.TestCase):
    def test_resumable_upload_recovers_from_a_503(self):
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeYouTube)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_port}"
        try:
            root = Path(tempfile.mkdtemp())
            video = root / "v.mp4"
            payload = bytes(range(256)) * 4096 * 3  # 3 MiB
            video.write_bytes(payload)
            up = youtube.YouTubeUploader(base_upload=f"{base}/upload", token_url=f"{base}/token", thumb_url=f"{base}/thumb")
            res = up.upload(video, youtube.request_body({"title": "t", "contains_synthetic_media": False}), "t", chunk=1024 * 1024)
            self.assertEqual(res["id"], "FAKE123")
            self.assertTrue(FakeYouTube.failed_once)
            self.assertEqual(bytes(FakeYouTube.received), payload)
            shutil.rmtree(root)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_body_is_always_private(self):
        b = youtube.request_body({"title": "x", "contains_synthetic_media": True})
        self.assertEqual(b["status"]["privacyStatus"], "private")
        self.assertTrue(b["status"]["containsSyntheticMedia"])


if __name__ == "__main__":
    unittest.main()

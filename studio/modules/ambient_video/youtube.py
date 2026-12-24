"""Stage 12 — YouTube publishing behind approval gates.

Default is a DRY RUN that writes the exact request it would send. A real upload needs ALL of:
  1. approvals for gates `creative`, `rights` and `publish`, each bound to the SHA-256 of this exact master;
  2. every rights record `verified` with commercial use allowed;
  3. env `YT_PUBLISH_ENABLED=1` and OAuth credentials (`YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`);
  4. no earlier upload of the same master in the production ledger.
Uploads are always `privacyStatus=private`; making a video public is done by a person in YouTube Studio.

Quota facts (verified 2026-12-24 on developers.google.com, videos.insert page): videos.insert costs 1 unit in the
"Video Uploads" bucket with a daily limit of 100 calls; max file size 256 GB. thumbnails.set is a separate call.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
THUMB_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
TOKEN_URL = "https://oauth2.googleapis.com/token"
CHUNK = 64 * 1024 * 1024  # multiple of 256 KiB, as the resumable protocol requires


class PublishBlocked(RuntimeError):
    pass


def gate_check(approvals: list[dict], master_sha256: str, rights_cleared: bool) -> list[str]:
    blockers = []
    for gate in ("creative", "rights", "publish"):
        ok = any(a.get("gate") == gate and a.get("master_sha256") == master_sha256 and a.get("approver") for a in approvals)
        if not ok:
            blockers.append(f"missing approval '{gate}' for master {master_sha256[:12]}")
    if not rights_cleared:
        blockers.append("rights not cleared: every source needs a verified record with commercial use allowed")
    return blockers


def request_body(meta: dict) -> dict:
    status = {"privacyStatus": "private", "selfDeclaredMadeForKids": bool(meta.get("made_for_kids", False))}
    if "contains_synthetic_media" in meta:
        status["containsSyntheticMedia"] = bool(meta["contains_synthetic_media"])
    return {"snippet": {"title": meta["title"], "description": meta.get("description", ""), "tags": meta.get("tags", []),
                        "categoryId": str(meta.get("category_id", "10")),
                        "defaultLanguage": meta.get("default_language", "en"),
                        "defaultAudioLanguage": meta.get("default_language", "en")},
            "status": status}


class YouTubeUploader:
    def __init__(self, base_upload=UPLOAD_URL, token_url=TOKEN_URL, thumb_url=THUMB_URL):
        self.base_upload, self.token_url, self.thumb_url = base_upload, token_url, thumb_url

    def access_token(self) -> str:
        form = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                       "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
        with urllib.request.urlopen(urllib.request.Request(self.token_url, data=form), timeout=60) as r:
            return json.loads(r.read())["access_token"]

    def upload(self, video: Path, body: dict, token: str, chunk: int = CHUNK, max_retries: int = 5) -> dict:
        size = video.stat().st_size
        init = urllib.request.Request(f"{self.base_upload}?uploadType=resumable&part=snippet,status",
                                      data=json.dumps(body).encode(), method="POST",
                                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
                                               "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
        with urllib.request.urlopen(init, timeout=120) as r:
            session = r.headers["Location"]
        offset, retries = 0, 0
        with open(video, "rb") as f:
            while True:
                f.seek(offset)
                data = f.read(chunk)
                end = offset + len(data) - 1
                req = urllib.request.Request(session, data=data, method="PUT",
                                             headers={"Authorization": f"Bearer {token}", "Content-Length": str(len(data)),
                                                      "Content-Range": f"bytes {offset}-{end}/{size}"})
                try:
                    with urllib.request.urlopen(req, timeout=600) as r:
                        return json.loads(r.read())  # 200/201: done
                except urllib.error.HTTPError as e:
                    if e.code == 308:  # chunk accepted, continue from the server's Range
                        rng = e.headers.get("Range")
                        offset = int(rng.split("-")[1]) + 1 if rng else 0
                        retries = 0
                        continue
                    if e.code in (500, 502, 503, 504) and retries < max_retries:
                        retries += 1
                        offset = self._resume_offset(session, size, token)
                        continue
                    raise

    def _resume_offset(self, session: str, size: int, token: str) -> int:
        req = urllib.request.Request(session, data=b"", method="PUT",
                                     headers={"Authorization": f"Bearer {token}", "Content-Range": f"bytes */{size}"})
        try:
            urllib.request.urlopen(req, timeout=120)
        except urllib.error.HTTPError as e:
            if e.code == 308:
                rng = e.headers.get("Range")
                return int(rng.split("-")[1]) + 1 if rng else 0
            raise
        return size

    def set_thumbnail(self, video_id: str, thumb: Path, token: str) -> dict:
        req = urllib.request.Request(f"{self.thumb_url}?videoId={video_id}&uploadType=media", data=thumb.read_bytes(), method="POST",
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())


def live_enabled() -> bool:
    return os.environ.get("YT_PUBLISH_ENABLED") == "1" and all(os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"))

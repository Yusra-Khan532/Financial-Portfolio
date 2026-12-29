"""Uploaded documents live in MongoDB. Only the pictures of older articles are kept beside the code; no document may be committed there."""
import subprocess
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]


def test_no_uploaded_document_is_kept_in_the_code():
    tracked = subprocess.run(["git", "ls-files", "content_uploads", "portfolio_data/sources"], cwd=BACKEND, capture_output=True, text=True, check=True).stdout.split()
    assert tracked, "run this test in a git checkout"
    assert [f for f in tracked if not f.endswith((".png", ".jpg", ".jpeg", ".webp", ".gitkeep"))] == []

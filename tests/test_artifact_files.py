"""artifact_files.py: dist/ → publish_files batches, with the self-containment guard."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import artifact_files as af  # noqa: E402


def site(tmp_path, pages):
    for rel, text in pages.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return tmp_path


def run(capsys, dist):
    rc = af.main([str(dist)])
    out, err = capsys.readouterr()
    return rc, (json.loads(out) if rc == 0 else None), err


def test_project_site_index_first_and_title(tmp_path, capsys):
    d = site(tmp_path, {"s/b/index.html": "<p>b</p>", "s/a/index.html": "<p>a</p>",
                        "index.html": "<title>repo: Claude Code sessions &amp; more</title>"})
    rc, out, _ = run(capsys, d)
    assert rc == 0
    assert [f["as"] for f in out["batches"][0]] == ["index.html", "s/a/index.html", "s/b/index.html"]
    assert out["title"] == "repo: Claude Code sessions & more"
    assert all(Path(f["path"]).is_absolute() for f in out["batches"][0])


def test_refuses_external_loads_but_allows_links(tmp_path, capsys):
    ok = site(tmp_path / "ok", {"index.html": '<a href="https://example.com">x</a><script>let u="http://x"</script>'})
    assert run(capsys, ok)[0] == 0
    for bad in ('<script src="https://cdn.example/x.js"></script>',
                "<link rel=stylesheet href='//fonts.example/a.css'>",
                '<img alt="" src=http://example.com/a.png>'):
        d = site(tmp_path / str(abs(hash(bad))), {"index.html": "ok", "s/x/index.html": bad})
        rc, _, err = run(capsys, d)
        assert rc == 1 and "s/x/index.html" in err and "self-contained" in err


def test_missing_index(tmp_path, capsys):
    rc, _, err = run(capsys, site(tmp_path, {"s/a/index.html": "x"}))
    assert rc == 1 and "index.html not found" in err


def test_batches_respect_file_count(tmp_path, monkeypatch):
    site(tmp_path, {"index.html": "i", **{f"s/{i:03d}/index.html": "x" for i in range(5)}})
    monkeypatch.setattr(af, "MAX_FILES", 2)
    b = af.batches(tmp_path)
    assert [len(x) for x in b] == [2, 2, 2] and b[0][0]["as"] == "index.html"

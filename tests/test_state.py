from capstone.state import RunState


def test_resume_skips_done(tmp_path):
    db = tmp_path / "s.db"
    RunState(db).put("r1", "image", "done", job_id="j1", output={"uri": "s3://x"})
    assert RunState(db).is_done("r1", "image")
    assert not RunState(db).is_done("r1", "speech")

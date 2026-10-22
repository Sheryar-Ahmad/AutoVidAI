"""Behavioral coverage for durable jobs, free providers and publishing recovery."""

import json
import os
from pathlib import Path
import threading
import wave
from unittest.mock import Mock, MagicMock
import pytest

from autovid_ai.database import Database
from autovid_ai.settings import Settings
from autovid_ai.pipeline import JobQueue, validate_options
from autovid_ai.script_generator import generate_script
from autovid_ai.subtitle_engine import ass_text, chunks, stamp, write_subtitles
from autovid_ai.video_editor import audio_duration, make_card, run_ffmpeg
from autovid_ai.upload_manager import validate_metadata


def options(**overrides):
    return {"topic": "How backups protect your files", "script": "Keep three copies of the files you cannot replace.",
            "reviewed": True, "format": "Landscape 16:9", "subtitles": True, **overrides}


@pytest.fixture
def db(tmp_path):
    return Database(tmp_path / "history.db")


def test_history_survives_restart_and_recovers_interrupted_jobs(db):
    video_id = db.create(options())
    db.update(video_id, status="processing", progress=43)
    recovered = Database(db.path).get(video_id)
    assert recovered["status"] == "interrupted"
    assert recovered["progress"] == 43
    assert recovered["options"]["topic"] == options()["topic"]


def test_upload_claim_blocks_duplicate_and_unknown_outcomes(db):
    video_id = db.create(options())
    db.update(video_id, status="created")
    db.claim_upload(video_id)
    with pytest.raises(ValueError):
        db.claim_upload(video_id)
    recovered = Database(db.path)
    assert recovered.get(video_id)["upload_state"] == "unknown"
    with pytest.raises(ValueError):
        recovered.claim_upload(video_id)


def test_encrypted_secrets_survive_save_without_losing_tokens(tmp_path):
    store = Settings(tmp_path / "config")
    store.save({"pexels_key": "secret-pexels-value", "youtube_token": '{"refresh_token":"private"}'})
    store.save({"model": "test-local-model"})
    disk = store.path.read_text()
    assert "secret-pexels-value" not in disk
    assert '"refresh_token"' not in disk
    restored = Settings(tmp_path / "config").load()
    assert restored["pexels_key"] == "secret-pexels-value"
    assert json.loads(restored["youtube_token"])["refresh_token"] == "private"


@pytest.mark.parametrize("change", [{"reviewed": False}, {"script": "tiny"}, {"topic": ""}, {"format": "4K"}, {"script": "word " * 1801}])
def test_invalid_jobs_fail_before_queueing(change):
    with pytest.raises(ValueError):
        validate_options(options(**change))


def test_ass_escapes_formatting_and_subtitle_boundaries(tmp_path):
    scenes = [{"text": "one two three four five six seven eight nine", "duration": 9.0},
              {"text": "next scene", "duration": 2.0}]
    assert write_subtitles(scenes, tmp_path) == 11
    srt = (tmp_path / "captions.srt").read_text()
    assert "00:00:00,000 --> 00:00:07,000" in srt
    assert "00:00:09,000 --> 00:00:11,000" in srt
    assert "{" not in ass_text(r"{\pos(0,0)} hello")
    assert stamp(59.9999) == "00:01:00,000"


def test_long_text_chunking_does_not_drop_words():
    text = " ".join(f"word{index}" for index in range(203))
    result = chunks(text)
    assert " ".join(result) == text
    assert max(len(p.split()) for p in result) <= 45


def test_cloud_model_rejected_without_any_request(monkeypatch):
    request = Mock()
    monkeypatch.setattr("autovid_ai.script_generator.requests.post", request)
    with pytest.raises(ValueError):
        generate_script("test", 3, "Educational", "gpt-oss:120b-cloud")
    request.assert_not_called()


def test_local_ai_uses_loopback_and_never_paid_fallback(monkeypatch):
    import requests
    request = Mock(side_effect=requests.ConnectionError("offline"))
    monkeypatch.setattr("autovid_ai.script_generator.requests.post", request)
    with pytest.raises(RuntimeError, match="No paid API"):
        generate_script("test", 3, "Educational", "qwen2.5:3b")
    assert request.call_count == 1
    assert request.call_args.args[0] == "http://127.0.0.1:11434/api/generate"


@pytest.mark.parametrize("metadata", [{"title": ""}, {"title": "x" * 101}, {"title": "<x>"},
    {"title": "ok", "description": "x" * 5001}, {"title": "ok", "tags": ["x" * 501]}])
def test_youtube_metadata_limits(metadata):
    with pytest.raises(ValueError):
        validate_metadata(metadata)


def test_cancelled_job_does_not_synthesize_and_cleans_temp(db, tmp_path, monkeypatch):
    monkeypatch.setattr("autovid_ai.pipeline.DATA", tmp_path)
    speech = Mock()
    monkeypatch.setattr("autovid_ai.pipeline.synthesize", speech)
    cancel = threading.Event()
    cancel.set()
    video_id = db.create(options())
    jobs = JobQueue(db, Settings(tmp_path / "config"))
    jobs.run(video_id, options(), {}, cancel)
    assert db.get(video_id)["status"] == "cancelled"
    speech.assert_not_called()
    assert not (tmp_path / "temp" / f"job_{video_id}").exists()
    jobs.close()


def test_failed_speech_is_recorded_without_fake_success(db, tmp_path, monkeypatch):
    monkeypatch.setattr("autovid_ai.pipeline.DATA", tmp_path)
    monkeypatch.setattr("autovid_ai.pipeline.synthesize", Mock(side_effect=RuntimeError("Speech unavailable")))
    video_id = db.create(options())
    jobs = JobQueue(db, Settings(tmp_path / "config"))
    jobs.run(video_id, options(), {"voice_provider": "windows"}, threading.Event())
    assert db.get(video_id)["status"] == "failed"
    assert "Speech unavailable" in db.get(video_id)["message"]
    assert not (tmp_path / "output" / f"video_{video_id:05d}" / "video.mp4").exists()
    jobs.close()


def test_real_ffmpeg_render_with_burned_captions(tmp_path):
    from autovid_ai.video_editor import render_video
    card = make_card(tmp_path / "card.png", "Keep your files safe", "A backup is a separate copy.")
    audio = tmp_path / "voice_000.wav"
    with wave.open(str(audio), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(24000)
        file.writeframes(b"\x00\x00" * 24000)
    scenes = [{"text": "A backup is a separate copy.", "duration": audio_duration(audio), "audio": audio, "media": card}]
    write_subtitles(scenes, tmp_path)
    result = render_video(tmp_path, scenes, options(), lambda p,m: None, threading.Event())
    assert result.stat().st_size > 1000
    # Decoding the MP4 verifies that both streams and the encoded frame are usable.
    run_ffmpeg(["-i", result, "-frames:v", "1", tmp_path / "decoded.png"])
    from PIL import Image
    with Image.open(tmp_path / "decoded.png") as image:
        assert image.size == (1920, 1080)


@pytest.mark.skipif(os.name != "nt", reason="Windows speech integration")
def test_real_offline_windows_narration(tmp_path):
    from autovid_ai.voice_engine import synthesize
    audio = synthesize("Keep a separate copy of important files.", tmp_path / "speech.wav", {"voice_provider": "windows"})
    assert 0.5 < audio_duration(audio) < 20


@pytest.mark.parametrize("outcome,expected", [("success", "uploaded"), ("timeout", "unknown"), ("quota", "failed")])
def test_youtube_upload_outcomes_and_duplicate_guard(db, tmp_path, monkeypatch, outcome, expected):
    pytest.importorskip("googleapiclient")
    from autovid_ai import upload_manager
    from googleapiclient.errors import HttpError
    import httplib2
    video = tmp_path / "rendered.mp4"
    video.write_bytes(b"test upload fixture; no network request is made")
    video_id = db.create(options())
    db.update(video_id, status="created", result={"video": str(video)})
    request = Mock()
    if outcome == "success":
        request.next_chunk.return_value = (None, {"id": "example_video_id"})
    elif outcome == "timeout":
        request.next_chunk.side_effect = TimeoutError("Connection lost after upload")
    else:
        request.next_chunk.side_effect = HttpError(httplib2.Response({"status": "403"}), b'{"error":{"message":"quotaExceeded"}}')
    service = MagicMock()
    service.__enter__.return_value = service
    service.videos.return_value.insert.return_value = request
    monkeypatch.setattr("googleapiclient.discovery.build", Mock(return_value=service))
    monkeypatch.setattr(upload_manager, "credentials", Mock(return_value=object()))
    settings = Settings(tmp_path / "config")
    metadata = {"title": "A useful original explanation", "tags": ["backups"]}
    if outcome == "success":
        url = upload_manager.upload_youtube(db, settings, video_id, metadata)
        assert url.endswith("example_video_id")
        assert db.get(video_id)["youtube_id"] == "example_video_id"
        with pytest.raises(ValueError):
            upload_manager.upload_youtube(db, settings, video_id, metadata)
        assert request.next_chunk.call_count == 1
        body = service.videos.return_value.insert.call_args.kwargs["body"]
        assert body["status"]["privacyStatus"] == "private"
    else:
        with pytest.raises(RuntimeError):
            upload_manager.upload_youtube(db, settings, video_id, metadata)
    assert db.get(video_id)["upload_state"] == expected
    assert len(db.uploads()) == 1


def test_no_pexels_key_makes_no_external_request(tmp_path, monkeypatch):
    from autovid_ai.media_fetcher import fetch_footage
    request = Mock()
    monkeypatch.setattr("autovid_ai.media_fetcher.requests.get", request)
    assert fetch_footage("nature", "", tmp_path) == ([], [])
    request.assert_not_called()


@pytest.mark.skipif(os.name != "nt" and not os.environ.get("DISPLAY"), reason="Needs a Tk display")
def test_gui_pages_initialize_and_small_window_can_scroll(tmp_path, monkeypatch):
    from autovid_ai import gui
    monkeypatch.setattr(gui, "Database", lambda: Database(tmp_path / "gui.db"))
    monkeypatch.setattr(gui, "Settings", lambda: Settings(tmp_path / "config"))
    monkeypatch.setattr(gui, "DATA", tmp_path)
    app = gui.App()
    app.withdraw()
    try:
        for name in app.pages:
            app.show(name)
            app.update_idletasks()
            app.layout_content()
            region = list(map(float, app.canvas.cget("scrollregion").split()))
            assert region[3] >= app.pages[name].winfo_reqheight()
        app.load_sample()
        assert len(app.script.get("1.0", "end").split()) > 250
        assert len(app.pages) == 7
        app.script.delete("1.0","end")
        app.sample_choice.set("How drones fly")
        app.load_sample()
        app.update_idletasks()
        assert app.presentation.get() == "Animated drone explainer"
        assert len(app.plan_tree.get_children()) == 6
    finally:
        app.jobs.close()
        app.destroy()


def test_fast_shot_plan_preserves_narration_and_shortens_scenes():
    from autovid_ai.explainers import plan_scenes
    text = " ".join(f"word{index}" for index in range(100))
    plan = plan_scenes(text,"Example mechanism","Fast visual explainer")
    assert " ".join(p["text"] for p in plan) == text
    assert max(len(p["text"].split()) for p in plan) <= 22
    assert len(plan) > len(plan_scenes(text,"Example mechanism"))


def test_drone_visuals_keep_six_explicit_narration_scenes():
    from autovid_ai.explainers import DRONE_SCRIPT,DRONE_TOPIC,plan_scenes
    plan = plan_scenes(DRONE_SCRIPT,DRONE_TOPIC,"Animated drone explainer")
    assert len(plan) == 6
    assert [p["animation"] for p in plan] == ["reveal","thrust","balance","tilt","inside","feedback"]
    with pytest.raises(ValueError,match="six"):
        plan_scenes("This script does not have six scene paragraphs.",DRONE_TOPIC,"Animated drone explainer")


def test_scene_assignment_rejects_missing_shots_and_normalizes_indices(tmp_path):
    image = make_card(tmp_path / "test.png","A useful explanation")
    normalized = validate_options(options(scene_media={0:str(image)}))
    assert normalized["scene_media"] == {"0":str(image)}
    with pytest.raises(ValueError,match="outside"):
        validate_options(options(scene_media={"20":str(image)}))


def test_original_drone_geometry_animates_without_external_assets():
    from autovid_ai.animation_engine import frame
    from PIL import ImageChops
    scene = {"animation":"inside","heading":"POWER + SENSORS + CONTROL."}
    first = frame(scene,0,8,(540,960))
    later = frame(scene,3,8,(540,960))
    assert first.size == (540,960)
    assert ImageChops.difference(first,later).getbbox() is not None


def test_actual_animation_encodes_and_cancels(tmp_path):
    from autovid_ai.animation_engine import render_scene
    scene = {"animation":"thrust","heading":"PUSH AIR DOWN.","duration":.3}
    target = tmp_path / "animation.mp4"
    render_scene(scene,target,(540,960),threading.Event())
    assert target.stat().st_size > 1000
    cancelled = threading.Event()
    cancelled.set()
    from autovid_ai.video_editor import Cancelled
    with pytest.raises(Cancelled):
        render_scene(scene,tmp_path / "cancelled.mp4",(540,960),cancelled)


def test_short_explainer_captions_leave_room_for_platform_controls(tmp_path):
    write_subtitles([{"text":"one two three four five six seven","duration":7}],tmp_path,portrait=True,fast=True)
    srt = (tmp_path / "captions.srt").read_text()
    assert "one two three four five\n" in srt
    assert "six seven\n" in srt
    ass = (tmp_path / "captions.ass").read_text()
    assert "70,70,240,1" in ass

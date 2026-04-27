from pathlib import Path

from PIL import Image, ImageDraw

from design_smoke.diff import compare_image_pair


def _create_image(path: Path, with_box: bool) -> None:
    image = Image.new("RGB", (200, 120), color="white")
    if with_box:
        draw = ImageDraw.Draw(image)
        draw.rectangle((30, 30, 90, 80), fill="black")
    image.save(path)


def test_no_change_detected(tmp_path: Path):
    prev = tmp_path / "prev.png"
    curr = tmp_path / "curr.png"
    _create_image(prev, with_box=False)
    _create_image(curr, with_box=False)

    changed, details = compare_image_pair(
        previous_image=prev,
        current_image=curr,
        diff_output_path=tmp_path / "diff.png",
        overlay_output_path=tmp_path / "overlay.png",
        threshold=20,
        min_diff_area=10,
        min_diff_percent=0,
    )
    assert not changed
    assert details["boxes"] == []


def test_change_detected_and_outputs_written(tmp_path: Path):
    prev = tmp_path / "prev.png"
    curr = tmp_path / "curr.png"
    _create_image(prev, with_box=False)
    _create_image(curr, with_box=True)

    diff_path = tmp_path / "diff.png"
    overlay_path = tmp_path / "overlay.png"
    changed, details = compare_image_pair(
        previous_image=prev,
        current_image=curr,
        diff_output_path=diff_path,
        overlay_output_path=overlay_path,
        threshold=20,
        min_diff_area=10,
        min_diff_percent=0,
    )
    assert changed
    assert details["boxes"]
    assert details["changed_percent"] > 0
    assert diff_path.exists()
    assert overlay_path.exists()


def test_change_below_percent_threshold_is_ignored(tmp_path: Path):
    prev = tmp_path / "prev.png"
    curr = tmp_path / "curr.png"
    _create_image(prev, with_box=False)
    _create_image(curr, with_box=True)

    diff_path = tmp_path / "diff.png"
    overlay_path = tmp_path / "overlay.png"
    changed, details = compare_image_pair(
        previous_image=prev,
        current_image=curr,
        diff_output_path=diff_path,
        overlay_output_path=overlay_path,
        threshold=20,
        min_diff_area=10,
        min_diff_percent=50,
    )
    assert not changed
    assert details["boxes"]
    assert not diff_path.exists()
    assert not overlay_path.exists()

import pytest
from PIL import Image

from mangacrisp_app import fast_correction

pytestmark = pytest.mark.skipif(not fast_correction.available(), reason="optional OpenCV")


def test_fast_color_alpha_and_original_survive(tmp_path):
    source = tmp_path / "画像.png"
    output = tmp_path / "cache" / "corrected.png"
    Image.new("RGBA", (56, 82), (122, 160, 111, 92)).save(source)
    data = source.read_bytes()
    result = fast_correction.run_fast(source, output)
    assert result.returncode == 0 and result.output_size == output.stat().st_size
    with Image.open(output) as frame:
        assert frame.size == (112, 164)
        assert frame.getpixel((51, 33)) == (122, 160, 111, 92)
    assert source.read_bytes() == data
    assert list(output.parent.iterdir()) == [output]


def test_fast_failure_leaves_old_cache(tmp_path, monkeypatch):
    source, result = tmp_path / "big.png", tmp_path / "output.png"
    Image.new("RGB", (10, 10), "red").save(source)
    result.write_bytes(b"old")
    monkeypatch.setattr(fast_correction, "MAX_SOURCE_PIXELS", 99)
    with pytest.raises(ValueError):
        fast_correction.run_fast(source, result)
    assert result.read_bytes() == b"old"

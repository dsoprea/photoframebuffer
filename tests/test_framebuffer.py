"""Tests for pfb.framebuffer."""

import datetime
import os
import tempfile
import unittest
import unittest.mock

import numpy
import PIL.Image

import pfb.framebuffer


def _make_fb(width: int = 800, height: int = 600, bpp: int = 32) -> tuple:
    """Return a Framebuffer backed by a mock libpyfb instance."""
    mock_libpyfb_fb = unittest.mock.MagicMock()
    mock_libpyfb_fb.screenx = width
    mock_libpyfb_fb.screeny = height
    mock_libpyfb_fb.bpp = bpp
    mock_libpyfb_fb.fb = unittest.mock.MagicMock()

    with unittest.mock.patch("pfb.libpyfb.Framebuffer", return_value=mock_libpyfb_fb):
        fb = pfb.framebuffer.Framebuffer("/dev/fb0")

    return fb, mock_libpyfb_fb


class TestFitImage(unittest.TestCase):
    def setUp(self):
        self.fb, _ = _make_fb(800, 600)

    def test_output_is_screen_size(self):
        # Any input image must produce a canvas of exactly screen dimensions.
        img = PIL.Image.new("RGB", (1920, 1080))
        result = self.fb._fit_image(img)
        self.assertEqual(result.size, (800, 600))

    def test_wide_image_letterboxed(self):
        # A wider-than-screen image must be pillar/letterboxed with black rows.
        img = PIL.Image.new("RGB", (1600, 200), (255, 255, 255))
        result = self.fb._fit_image(img)
        arr = numpy.array(result)
        # Top row should be black padding.
        self.assertTrue(numpy.all(arr[0] == 0))

    def test_tall_image_pillarboxed(self):
        # A taller-than-screen image must be pillarboxed with black columns.
        img = PIL.Image.new("RGB", (100, 1200), (255, 255, 255))
        result = self.fb._fit_image(img)
        arr = numpy.array(result)
        # Left column should be black padding.
        self.assertTrue(numpy.all(arr[:, 0] == 0))

    def test_rgba_converted_to_rgb(self):
        # RGBA input must be converted to RGB before encoding.
        img = PIL.Image.new("RGBA", (800, 600), (255, 0, 0, 128))
        result = self.fb._fit_image(img)
        self.assertEqual(result.mode, "RGB")

    def test_exact_size_image_no_padding(self):
        # An image that exactly matches screen dimensions needs no padding.
        img = PIL.Image.new("RGB", (800, 600), (128, 64, 32))
        result = self.fb._fit_image(img)
        arr = numpy.array(result)
        self.assertTrue(numpy.all(arr == numpy.array([128, 64, 32])))


class TestEncode32bpp(unittest.TestCase):
    def setUp(self):
        # 1×1 screen simplifies byte-level assertions.
        self.fb, _ = _make_fb(1, 1, 32)

    def test_pure_red_maps_to_bgrt(self):
        # Red (255,0,0) → B=0, G=0, R=255, T=0
        img = PIL.Image.new("RGB", (1, 1), (255, 0, 0))
        self.assertEqual(self.fb._encode(img), bytes([0, 0, 255, 0]))

    def test_pure_green_maps_to_bgrt(self):
        # Green (0,255,0) → B=0, G=255, R=0, T=0
        img = PIL.Image.new("RGB", (1, 1), (0, 255, 0))
        self.assertEqual(self.fb._encode(img), bytes([0, 255, 0, 0]))

    def test_pure_blue_maps_to_bgrt(self):
        # Blue (0,0,255) → B=255, G=0, R=0, T=0
        img = PIL.Image.new("RGB", (1, 1), (0, 0, 255))
        self.assertEqual(self.fb._encode(img), bytes([255, 0, 0, 0]))

    def test_output_length(self):
        # 4×3 image at 32 bpp → 4 * 3 * 4 bytes
        fb, _ = _make_fb(4, 3, 32)
        img = PIL.Image.new("RGB", (4, 3))
        self.assertEqual(len(fb._encode(img)), 48)


class TestEncode16bpp(unittest.TestCase):
    def setUp(self):
        self.fb, _ = _make_fb(1, 1, 16)

    def _decode(self, data: bytes) -> int:
        # Reconstruct the uint16 value from raw bytes using numpy's native endianness.
        return int(numpy.frombuffer(data, dtype=numpy.uint16)[0])

    def test_pure_red_rgb565(self):
        # Red: r=31 (255>>3), g=0, b=0 → 0xF800
        img = PIL.Image.new("RGB", (1, 1), (255, 0, 0))
        self.assertEqual(self._decode(self.fb._encode(img)), 0xF800)

    def test_pure_green_rgb565(self):
        # Green: r=0, g=63 (255>>2), b=0 → 0x07E0
        img = PIL.Image.new("RGB", (1, 1), (0, 255, 0))
        self.assertEqual(self._decode(self.fb._encode(img)), 0x07E0)

    def test_pure_blue_rgb565(self):
        # Blue: r=0, g=0, b=31 (255>>3) → 0x001F
        img = PIL.Image.new("RGB", (1, 1), (0, 0, 255))
        self.assertEqual(self._decode(self.fb._encode(img)), 0x001F)

    def test_output_length(self):
        # 4×3 image at 16 bpp → 4 * 3 * 2 bytes
        fb, _ = _make_fb(4, 3, 16)
        img = PIL.Image.new("RGB", (4, 3))
        self.assertEqual(len(fb._encode(img)), 24)


class TestApplyExifOrientation(unittest.TestCase):
    def test_rotates_landscape_pixels_to_portrait_for_orientation_6(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            image_path = os.path.join(temporary_directory, "oriented.jpg")
            source_image = PIL.Image.new("RGB", (40, 20), (255, 0, 0))
            exif = source_image.getexif()
            exif[274] = 6
            source_image.save(image_path, exif=exif)

            loaded_image = PIL.Image.open(image_path)
            corrected_image = pfb.framebuffer._apply_exif_orientation(loaded_image)

            self.assertEqual(corrected_image.size, (20, 40))

    def test_leaves_normal_orientation_unchanged(self):
        image = PIL.Image.new("RGB", (40, 20), (0, 255, 0))
        corrected_image = pfb.framebuffer._apply_exif_orientation(image)

        self.assertEqual(corrected_image.size, (40, 20))

    def test_applies_exif_when_orientation_tag_is_a_string(self):
        image = PIL.Image.new("RGB", (80, 40), (20, 60, 120))
        fake_exif = {274: "8"}

        with unittest.mock.patch.object(image, "getexif", return_value=fake_exif):
            corrected_image = pfb.framebuffer._apply_exif_orientation(image)

        self.assertEqual(corrected_image.size, (40, 80))

    def test_rotates_sample_orientation_8_jpeg_by_negative_ninety_degrees(self):
        sample_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "85e172567e404bec90da8876c8027e2e1d3bb751.jpg",
        )
        if not os.path.isfile(sample_path):
            self.skipTest("sample orientation JPEG is not present")

        loaded_image = PIL.Image.open(sample_path)
        corrected_image = pfb.framebuffer._apply_exif_orientation(loaded_image)
        manual_rotation = loaded_image.rotate(90, expand=True)

        self.assertEqual(corrected_image.size, (614, 1094))
        self.assertTrue(
            numpy.array_equal(numpy.array(corrected_image), numpy.array(manual_rotation)),
        )


class TestExtractExifTimestampModel(unittest.TestCase):
    def _make_img(self, exif_dict: dict) -> PIL.Image.Image:
        # Return a mock image whose getexif() returns the given dict.
        img = unittest.mock.MagicMock(spec=PIL.Image.Image)
        img.getexif.return_value = exif_dict
        return img

    def test_returns_both_when_present(self):
        img = self._make_img({36867: "2024:01:15 10:30:00", 272: "Canon EOS R5"})
        ts, model = pfb.framebuffer._extract_exif_timestamp_model(img)
        self.assertEqual(ts, "2024:01:15 10:30:00")
        self.assertEqual(model, "Canon EOS R5")

    def test_timestamp_only(self):
        img = self._make_img({36867: "2024:01:15 10:30:00"})
        ts, model = pfb.framebuffer._extract_exif_timestamp_model(img)
        self.assertEqual(ts, "2024:01:15 10:30:00")
        self.assertIsNone(model)

    def test_model_only(self):
        img = self._make_img({272: "Nikon Z9"})
        ts, model = pfb.framebuffer._extract_exif_timestamp_model(img)
        self.assertIsNone(ts)
        self.assertEqual(model, "Nikon Z9")

    def test_falls_back_to_datetime_when_original_absent(self):
        img = self._make_img({306: "2024:06:01 08:00:00"})
        ts, model = pfb.framebuffer._extract_exif_timestamp_model(img)
        self.assertEqual(ts, "2024:06:01 08:00:00")
        self.assertIsNone(model)

    def test_getexif_exception_returns_none_tuple(self):
        img = unittest.mock.MagicMock(spec=PIL.Image.Image)
        img.getexif.side_effect = Exception("no exif")
        ts, model = pfb.framebuffer._extract_exif_timestamp_model(img)
        self.assertIsNone(ts)
        self.assertIsNone(model)


class TestFormatMtimeGutterTimestamp(unittest.TestCase):
    def test_formats_mtime_like_exif_with_suffix(self):
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as handle:
            image_path = handle.name

        try:
            expected_seconds = 1705320600.0
            os.utime(image_path, (expected_seconds, expected_seconds))
            expected_label = \
                datetime.datetime.fromtimestamp(expected_seconds).strftime("%Y:%m:%d %H:%M:%S")
            expected_label = "{expected_label} (MTIME)".format(expected_label=expected_label)
            self.assertEqual(
                pfb.framebuffer._format_mtime_gutter_timestamp(image_path),
                expected_label,
            )
        finally:
            os.remove(image_path)


class TestSlideshowGutterLine(unittest.TestCase):
    def test_joins_basename_model_timestamp_in_that_order(self):
        lines: list[str] = []

        def _capture(_draw, _x, _y, text, _font):
            lines.append(text)

        img = PIL.Image.new("RGB", (320, 80))
        with unittest.mock.patch(
            "pfb.framebuffer._draw_white_outlined_text",
            side_effect=_capture,
        ):
            pfb.framebuffer._draw_slideshow_gutter(
                img,
                40,
                "/photos/vacation/beach.jpg",
                "2024:07:04 12:00:00",
                "RICOH GR III",
            )
        self.assertEqual(lines[-1], "beach.jpg    RICOH GR III    2024:07:04 12:00:00")

    def test_shows_mtime_suffix_when_no_exif_timestamp(self):
        lines: list[str] = []

        def _capture(_draw, _x, _y, text, _font):
            lines.append(text)

        img = PIL.Image.new("RGB", (320, 80))
        with unittest.mock.patch(
            "pfb.framebuffer._draw_white_outlined_text",
            side_effect=_capture,
        ):
            pfb.framebuffer._draw_slideshow_gutter(
                img,
                40,
                "/photos/vacation/beach.jpg",
                "2024:07:04 12:00:00 (MTIME)",
                None,
            )
        self.assertEqual(lines[-1], "beach.jpg    2024:07:04 12:00:00 (MTIME)")


class TestClear(unittest.TestCase):
    def test_seeks_and_writes_full_frame(self):
        fb, mock_libpyfb_fb = _make_fb(4, 3, 32)
        fb.clear()
        mock_libpyfb_fb.fb.seek.assert_called_once_with(0)
        written = mock_libpyfb_fb.fb.write.call_args[0][0]
        self.assertEqual(len(written), 4 * 3 * 4)

    def test_16bpp_output_length(self):
        fb, mock_libpyfb_fb = _make_fb(5, 2, 16)
        fb.clear()
        written = mock_libpyfb_fb.fb.write.call_args[0][0]
        self.assertEqual(len(written), 5 * 2 * 2)


class TestDisplayImage(unittest.TestCase):
    def test_seeks_to_zero_before_write(self):
        # display_image must seek to offset 0 before writing so prior content is overwritten.
        fb, mock_libpyfb_fb = _make_fb(2, 2, 32)
        with unittest.mock.patch("PIL.Image.open", return_value=PIL.Image.new("RGB", (2, 2))):
            fb.display_image("/fake/image.jpg")
        mock_libpyfb_fb.fb.seek.assert_called_once_with(0)

    def test_write_called_once(self):
        fb, mock_libpyfb_fb = _make_fb(2, 2, 32)
        with unittest.mock.patch("PIL.Image.open", return_value=PIL.Image.new("RGB", (2, 2))):
            fb.display_image("/fake/image.jpg")
        mock_libpyfb_fb.fb.write.assert_called_once()

    def test_written_data_length_32bpp(self):
        # For a 4×3 screen at 32 bpp, exactly 48 bytes must be written.
        fb, mock_libpyfb_fb = _make_fb(4, 3, 32)
        with unittest.mock.patch("PIL.Image.open", return_value=PIL.Image.new("RGB", (4, 3))):
            fb.display_image("/fake/image.jpg")
        written = mock_libpyfb_fb.fb.write.call_args[0][0]
        self.assertEqual(len(written), 48)

    def test_written_data_length_16bpp(self):
        # For a 4×3 screen at 16 bpp, exactly 24 bytes must be written.
        fb, mock_libpyfb_fb = _make_fb(4, 3, 16)
        with unittest.mock.patch("PIL.Image.open", return_value=PIL.Image.new("RGB", (4, 3))):
            fb.display_image("/fake/image.jpg")
        written = mock_libpyfb_fb.fb.write.call_args[0][0]
        self.assertEqual(len(written), 24)

    def test_display_image_applies_exif_orientation(self):
        fb, _ = _make_fb(2, 2, 32)
        source_image = PIL.Image.new("RGB", (2, 2))

        with unittest.mock.patch("PIL.Image.open", return_value=source_image):
            with unittest.mock.patch(
                "pfb.framebuffer._apply_exif_orientation",
                return_value=source_image,
            ) as apply_orientation:
                fb.display_image("/fake/image.jpg")

        apply_orientation.assert_called_once_with(source_image)

    def test_slideshow_gutter_uses_mtime_when_exif_timestamp_missing(self):
        fb, _ = _make_fb(320, 80, 32)
        lines: list[str] = []

        def _capture(_draw, _x, _y, text, _font):
            lines.append(text)

        mock_img = unittest.mock.MagicMock(spec=PIL.Image.Image)
        mock_img.getexif.return_value = {}
        mock_img.convert.return_value = PIL.Image.new("RGB", (320, 40))
        mock_img.thumbnail = unittest.mock.MagicMock()

        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as handle:
            image_path = handle.name

        try:
            expected_seconds = 1705320600.0
            os.utime(image_path, (expected_seconds, expected_seconds))
            expected_label = \
                datetime.datetime.fromtimestamp(expected_seconds).strftime("%Y:%m:%d %H:%M:%S")
            expected_label = "{expected_label} (MTIME)".format(expected_label=expected_label)

            with unittest.mock.patch("PIL.Image.open", return_value=mock_img):
                with unittest.mock.patch(
                    "pfb.framebuffer._apply_exif_orientation",
                    side_effect=lambda image: image,
                ):
                    with unittest.mock.patch(
                        "pfb.framebuffer._draw_white_outlined_text",
                        side_effect=_capture,
                    ):
                        fb.display_image(image_path, slideshow_gutter=True)

            self.assertEqual(
                lines[-1],
                "{basename}    {expected_label}".format(
                    basename=os.path.basename(image_path),
                    expected_label=expected_label,
                ),
            )
        finally:
            os.remove(image_path)


if __name__ == "__main__":
    unittest.main()

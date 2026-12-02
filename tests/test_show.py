"""Tests for pfb.entrypoints.show."""

import contextlib
import unittest
import unittest.mock

import pfb.entrypoints.show


class TestShowMain(unittest.TestCase):
    def test_opens_framebuffer_with_given_device(self):
        mock_fb = unittest.mock.MagicMock()
        mock_kiosk = unittest.mock.MagicMock()

        @contextlib.contextmanager
        def _fake_kiosk(device_filepath):
            mock_kiosk(device_filepath)
            yield mock_fb

        with unittest.mock.patch("sys.argv", ["pfb_show", "/dev/fb0", "/img.jpg"]):
            with unittest.mock.patch(
                    "fbk.framebuffer.kiosk.framebuffer_kiosk",
                    side_effect=_fake_kiosk,
            ):
                with unittest.mock.patch("fbk.image.helper.display_image"):
                    pfb.entrypoints.show.main()
        mock_kiosk.assert_called_once_with("/dev/fb0")

    def test_calls_display_image_with_given_path(self):
        mock_fb = unittest.mock.MagicMock()

        @contextlib.contextmanager
        def _fake_kiosk(_device_filepath):
            yield mock_fb

        with unittest.mock.patch("sys.argv", ["pfb_show", "/dev/fb0", "/path/to/image.jpg"]):
            with unittest.mock.patch(
                    "fbk.framebuffer.kiosk.framebuffer_kiosk",
                    side_effect=_fake_kiosk,
            ):
                with unittest.mock.patch(
                        "fbk.image.helper.display_image",
                ) as display_image_mock:
                    pfb.entrypoints.show.main()
        display_image_mock.assert_called_once_with(mock_fb, "/path/to/image.jpg")


if __name__ == "__main__":
    unittest.main()
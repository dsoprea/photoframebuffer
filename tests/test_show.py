"""Tests for pfb.entrypoints.show."""

import unittest
import unittest.mock

import pfb.entrypoints.show


class TestShowMain(unittest.TestCase):
    def test_opens_framebuffer_with_given_device(self):
        mock_fb = unittest.mock.MagicMock()
        with unittest.mock.patch("sys.argv", ["pfb_show", "/dev/fb0", "/img.jpg"]):
            with unittest.mock.patch(
                    "framebuffer.linux_backend.LinuxFramebufferBackend",
            ) as mock_backend_cls:
                mock_backend = unittest.mock.MagicMock()
                mock_backend_cls.return_value = mock_backend
                with unittest.mock.patch(
                        "framebuffer.fb.Framebuffer",
                        return_value=mock_fb,
                ) as mock_cls:
                    with unittest.mock.patch("fbk.image.helper.display_image"):
                        pfb.entrypoints.show.main()
        mock_backend_cls.assert_called_once_with("/dev/fb0")
        mock_cls.assert_called_once_with(mock_backend)

    def test_calls_display_image_with_given_path(self):
        mock_fb = unittest.mock.MagicMock()
        with unittest.mock.patch("sys.argv", ["pfb_show", "/dev/fb0", "/path/to/image.jpg"]):
            with unittest.mock.patch(
                    "framebuffer.linux_backend.LinuxFramebufferBackend",
            ):
                with unittest.mock.patch("framebuffer.fb.Framebuffer", return_value=mock_fb):
                    with unittest.mock.patch("fbk.image.helper.display_image") as display_image_mock:
                        pfb.entrypoints.show.main()
        display_image_mock.assert_called_once_with(mock_fb, "/path/to/image.jpg")


if __name__ == "__main__":
    unittest.main()

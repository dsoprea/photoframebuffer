"""Tests for pfb.entrypoints.slideshow."""

import contextlib
import json
import pathlib
import tempfile
import unittest
import unittest.mock

import pfb.entrypoints.slideshow


class TestCollectFilesFromDirectory(unittest.TestCase):
    def test_lists_all_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            files = pfb.entrypoints.slideshow._collect_files(tmpdir, None, None)
            self.assertEqual(len(files), 2)

    def test_files_sorted(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            files = pfb.entrypoints.slideshow._collect_files(tmpdir, None, None)
            self.assertEqual(files, sorted(files))

    def test_excludes_subdirectories(self):
        # Subdirectories must not appear in the file list.
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "img.jpg").touch()
            (pathlib.Path(tmpdir) / "subdir").mkdir()
            files = pfb.entrypoints.slideshow._collect_files(tmpdir, None, None)
            self.assertEqual(len(files), 1)

    def test_empty_directory_returns_empty(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            files = pfb.entrypoints.slideshow._collect_files(tmpdir, None, None)
            self.assertEqual(files, [])


class TestCollectFilesFromFileList(unittest.TestCase):
    def test_reads_paths_from_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            list_file = pathlib.Path(tmpdir) / "list.txt"
            list_file.write_text("a.jpg\nb.jpg\n")
            files = pfb.entrypoints.slideshow._collect_files(str(list_file), None, None)
            self.assertEqual(files, ["a.jpg", "b.jpg"])

    def test_skips_blank_lines(self):
        # Blank lines in the file list must be ignored.
        with tempfile.TemporaryDirectory() as tmpdir:
            list_file = pathlib.Path(tmpdir) / "list.txt"
            list_file.write_text("a.jpg\n\nb.jpg\n")
            files = pfb.entrypoints.slideshow._collect_files(str(list_file), None, None)
            self.assertEqual(len(files), 2)

    def test_prepends_root_to_relative_paths(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            list_file = pathlib.Path(tmpdir) / "list.txt"
            list_file.write_text("a.jpg\n")
            files = pfb.entrypoints.slideshow._collect_files(str(list_file), None, "/photos")
            self.assertEqual(files, ["/photos/a.jpg"])

    def test_root_not_applied_when_absent(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            list_file = pathlib.Path(tmpdir) / "list.txt"
            list_file.write_text("a.jpg\n")
            files = pfb.entrypoints.slideshow._collect_files(str(list_file), None, None)
            self.assertEqual(files, ["a.jpg"])


class TestCollectFilesFilter(unittest.TestCase):
    def test_filter_retains_matching_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.png").touch()
            files = pfb.entrypoints.slideshow._collect_files(tmpdir, "*.jpg", None)
            self.assertEqual(len(files), 1)
            self.assertTrue(files[0].endswith("a.jpg"))

    def test_filter_no_match_returns_empty(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            files = pfb.entrypoints.slideshow._collect_files(tmpdir, "*.png", None)
            self.assertEqual(files, [])

    def test_filter_applied_to_filename_not_full_path(self):
        # The filter pattern must match only the filename, not the directory portion.
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "photo.jpg").touch()
            files = pfb.entrypoints.slideshow._collect_files(tmpdir, "photo.*", None)
            self.assertEqual(len(files), 1)


class TestReadKey(unittest.TestCase):
    def _call(self, stdin_bytes: bytes) -> str | None:
        # Mirror stdin by slicing the same buffer os.read would consume.
        buf = bytearray(stdin_bytes)

        def fake_read(_fd, nbytes):
            n = min(nbytes, len(buf))
            chunk = bytes(buf[:n])
            del buf[:n]
            return chunk

        def fake_select(rlist, wlist, xlist, timeout=None):
            # Ready whenever there are bytes left for the next os.read.
            if buf:
                return (rlist, [], [])
            return ([], [], [])

        with unittest.mock.patch("select.select", side_effect=fake_select):
            with unittest.mock.patch("os.read", side_effect=fake_read):
                return pfb.entrypoints.slideshow._read_key(5.0)

    def test_left_arrow(self):
        self.assertEqual(self._call(b"\x1b[D"), "left")

    def test_right_arrow(self):
        self.assertEqual(self._call(b"\x1b[C"), "right")

    def test_escape_quits(self):
        self.assertEqual(self._call(b"\x1b"), "quit")

    def test_timeout_returns_none(self):
        # When select reports stdin not ready, None must be returned.
        with unittest.mock.patch("select.select", return_value=([], [], [])):
            result = pfb.entrypoints.slideshow._read_key(5.0)
        self.assertIsNone(result)

    def test_unrecognised_key_returns_none(self):
        self.assertIsNone(self._call(b"x"))


class TestWaitForKey(unittest.TestCase):
    def test_non_tty_sleeps_and_returns_none(self):
        # When stdin is not a tty, _wait_for_key must sleep and return None.
        with unittest.mock.patch("os.isatty", return_value=False):
            with unittest.mock.patch("time.sleep") as mock_sleep:
                result = pfb.entrypoints.slideshow._wait_for_key(3.0)
        mock_sleep.assert_called_once_with(3.0)
        self.assertIsNone(result)

    def test_tty_uses_raw_mode_and_returns_key(self):
        # When stdin is a tty, raw mode must be set and the key returned.
        with unittest.mock.patch("os.isatty", return_value=True):
            with unittest.mock.patch("termios.tcgetattr", return_value=[]):
                with unittest.mock.patch("termios.tcsetattr"):
                    with unittest.mock.patch("tty.setraw"):
                        with unittest.mock.patch(
                            "pfb.entrypoints.slideshow._read_key", return_value="right"
                        ):
                            result = pfb.entrypoints.slideshow._wait_for_key(5.0)
        self.assertEqual(result, "right")

    def test_tty_restores_terminal_on_exception(self):
        # Terminal settings must be restored even if _read_key raises.
        saved = [object()]
        with unittest.mock.patch("os.isatty", return_value=True):
            with unittest.mock.patch("termios.tcgetattr", return_value=saved):
                with unittest.mock.patch("termios.tcsetattr") as mock_restore:
                    with unittest.mock.patch("tty.setraw"):
                        with unittest.mock.patch(
                            "pfb.entrypoints.slideshow._read_key", side_effect=RuntimeError
                        ):
                            with self.assertRaises(RuntimeError):
                                pfb.entrypoints.slideshow._wait_for_key(5.0)
        mock_restore.assert_called_once()


class TestLoadFilenameMappings(unittest.TestCase):
    def test_loads_json_object(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mappings_filepath = str(pathlib.Path(tmpdir) / "mappings.json")
            with open(mappings_filepath, "w") as mappings_file:
                json.dump({"original.jpg": "current.jpg"}, mappings_file)
            loaded = pfb.entrypoints.slideshow._load_filename_mappings(mappings_filepath)
            self.assertEqual(loaded, {"current.jpg": "original.jpg"})


class TestWriteDereferencedFilename(unittest.TestCase):
    def test_writes_mapped_original_filename(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output_filepath = str(pathlib.Path(tmpdir) / "current.txt")
            pfb.entrypoints.slideshow._write_dereferenced_filename(
                output_filepath,
                "/photos/current.jpg",
                {"current.jpg": "original.jpg"},
            )
            with open(output_filepath) as output_file:
                self.assertEqual(output_file.read(), "original.jpg\n")

    def test_writes_empty_string_when_unmapped(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output_filepath = str(pathlib.Path(tmpdir) / "current.txt")
            pfb.entrypoints.slideshow._write_dereferenced_filename(
                output_filepath,
                "/photos/unknown.jpg",
                {"current.jpg": "original.jpg"},
            )
            with open(output_filepath) as output_file:
                self.assertEqual(output_file.read(), "\n")


class TestSlideshowMain(unittest.TestCase):
    def _run(
        self,
        tmpdir: str,
        extra_args: list[str] = (),
        keys: list = (),
        max_displays: int | None = None,
        display_side_effects: list | None = None,
    ) -> unittest.mock.MagicMock:
        """Run main(), stopping after max_displays calls to display_image.

        _wait_for_key is mocked to return pre-canned keys then None (timeout).
        A private _Stop exception terminates the infinite loop once max_displays
        images have been shown, avoiding the need for any real sleeping.
        """
        if max_displays is None:
            max_displays = sum(1 for p in pathlib.Path(tmpdir).iterdir() if p.is_file())

        mock_fb = unittest.mock.MagicMock()
        display_image_mock = unittest.mock.MagicMock()
        if display_side_effects is not None:
            display_image_mock.side_effect = display_side_effects

        key_list = list(keys)

        class _Stop(Exception):
            pass

        def _key_side_effect(_fb, _path, _timeout):
            # Stop once max_displays images have been shown.
            n = display_image_mock.call_count
            if n >= max_displays:
                raise _Stop()
            # Return the pre-canned key for this display index, or None on timeout.
            return key_list[n - 1] if n - 1 < len(key_list) else None

        @contextlib.contextmanager
        def _fake_kiosk(_device_filepath):
            yield mock_fb

        argv = ["pfb_slideshow", "/dev/fb0", tmpdir, "--time", "0"] + list(extra_args)
        with unittest.mock.patch("sys.argv", argv):
            with unittest.mock.patch(
                    "fbk.console.stderr.stream_is_interactive_tty",
                    return_value=True,
            ):
                with unittest.mock.patch(
                        "fbk.framebuffer.kiosk.framebuffer_kiosk",
                        side_effect=_fake_kiosk,
                ):
                    with unittest.mock.patch(
                            "fbk.image.helper.display_image",
                            display_image_mock,
                    ):
                        with unittest.mock.patch(
                                "pfb.entrypoints.slideshow."
                                "_wait_for_navigation_or_timeout",
                                side_effect=_key_side_effect,
                        ):
                            try:
                                pfb.entrypoints.slideshow.main()
                            except _Stop:
                                pass
        mock_fb.display_image = display_image_mock

        return mock_fb

    def test_exits_when_no_files_found(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with unittest.mock.patch("sys.argv", ["pfb_slideshow", "/dev/fb0", tmpdir]):
                with self.assertRaises(SystemExit) as ctx:
                    pfb.entrypoints.slideshow.main()
                self.assertEqual(ctx.exception.code, 1)

    def test_displays_each_file(self):
        # Every file must be displayed once per pass.
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            mock_fb = self._run(tmpdir)
            self.assertEqual(mock_fb.display_image.call_count, 2)

    def test_opens_framebuffer_with_given_device(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            mock_fb = unittest.mock.MagicMock()

            class _Stop(Exception):
                pass

            display_image_mock = unittest.mock.MagicMock()

            def _key_side_effect(_fb, _path, _timeout):
                if display_image_mock.call_count >= 1:
                    raise _Stop()
                return None

            mock_kiosk = unittest.mock.MagicMock()

            @contextlib.contextmanager
            def _fake_kiosk(device_filepath):
                mock_kiosk(device_filepath)
                yield mock_fb

            with unittest.mock.patch("sys.argv", ["pfb_slideshow", "/dev/fb1", tmpdir, "--time", "0"]):
                with unittest.mock.patch(
                        "fbk.console.stderr.stream_is_interactive_tty",
                        return_value=True,
                ):
                    with unittest.mock.patch(
                            "fbk.framebuffer.kiosk.framebuffer_kiosk",
                            side_effect=_fake_kiosk,
                    ):
                        with unittest.mock.patch(
                                "fbk.image.helper.display_image",
                                display_image_mock,
                        ):
                            with unittest.mock.patch(
                                    "pfb.entrypoints.slideshow."
                                    "_wait_for_navigation_or_timeout",
                                    side_effect=_key_side_effect,
                            ):
                                try:
                                    pfb.entrypoints.slideshow.main()
                                except _Stop:
                                    pass
                mock_kiosk.assert_called_once_with("/dev/fb1")

    def test_right_key_advances_to_next_image(self):
        # A 'right' key press must advance to the next image immediately.
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            mock_fb = self._run(tmpdir, keys=["right"])
            displayed = [c.args[1] for c in mock_fb.display_image.call_args_list]
            self.assertTrue(displayed[0].endswith("a.jpg"))
            self.assertTrue(displayed[1].endswith("b.jpg"))

    def test_left_key_goes_to_previous_image(self):
        # After advancing to image 1, a 'left' key must redisplay image 0.
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            # timeout → b, left → back to a, then stop
            mock_fb = self._run(tmpdir, keys=[None, "left"], max_displays=3)
            displayed = [c.args[1] for c in mock_fb.display_image.call_args_list]
            self.assertTrue(displayed[0].endswith("a.jpg"))
            self.assertTrue(displayed[1].endswith("b.jpg"))
            self.assertTrue(displayed[2].endswith("a.jpg"))

    def test_left_key_at_first_image_stays(self):
        # Pressing left at the first image must redisplay it rather than going out of bounds.
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            mock_fb = self._run(tmpdir, keys=["left", "left"], max_displays=3)
            displayed = [c.args[1] for c in mock_fb.display_image.call_args_list]
            # First three displays are all a.jpg (left keeps index at 0).
            self.assertTrue(all(p.endswith("a.jpg") for p in displayed[:3]))

    def test_loops_after_list_exhausted(self):
        # After the last image the slideshow must loop back to the first.
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            mock_fb = self._run(tmpdir, max_displays=3)
            displayed = [c.args[1] for c in mock_fb.display_image.call_args_list]
            # Third display must be the first file again.
            self.assertEqual(displayed[0], displayed[2])

    def test_reshuffles_on_loop_with_random(self):
        # With --random, the list must be reshuffled at the start of each loop.
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            with unittest.mock.patch("random.shuffle") as mock_shuffle:
                self._run(tmpdir, extra_args=["--random"], max_displays=3)
            # Once for the initial shuffle, once when the list wraps around.
            self.assertEqual(mock_shuffle.call_count, 2)

    def test_no_reshuffle_on_loop_without_random(self):
        # Without --random, shuffle must never be called, even across loops.
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            with unittest.mock.patch("random.shuffle") as mock_shuffle:
                self._run(tmpdir, max_displays=3)
            mock_shuffle.assert_not_called()

    def test_random_flag_shuffles_order(self):
        # With --random, files must be shuffled before the first pass.
        with tempfile.TemporaryDirectory() as tmpdir:
            for name in ["a.jpg", "b.jpg", "c.jpg"]:
                (pathlib.Path(tmpdir) / name).touch()
            with unittest.mock.patch("random.shuffle") as mock_shuffle:
                self._run(tmpdir, extra_args=["--random"])
            self.assertGreaterEqual(mock_shuffle.call_count, 1)

    def test_no_random_flag_preserves_order(self):
        # Without --random, shuffle must not be called on the first pass.
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            with unittest.mock.patch("random.shuffle") as mock_shuffle:
                self._run(tmpdir)
            mock_shuffle.assert_not_called()

    def test_slideshow_enables_footer_gutter(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            mock_fb = self._run(tmpdir)
            mock_fb.display_image.assert_called_once_with(
                mock_fb,
                unittest.mock.ANY,
                slideshow_gutter=True,
            )

    def test_skips_unreadable_file_and_continues(self):
        # A file that raises on display must be skipped; remaining files still shown.
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            mock_fb = self._run(
                tmpdir,
                display_side_effects=[OSError("unreadable"), None],
            )
            self.assertEqual(mock_fb.display_image.call_count, 2)

    def test_quit_key_exits(self):
        # Escape must end the slideshow without looping to another image.
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            mock_fb = unittest.mock.MagicMock()
            display_image_mock = unittest.mock.MagicMock()
            @contextlib.contextmanager
            def _fake_kiosk(_device_filepath):
                yield mock_fb

            with unittest.mock.patch("sys.argv", ["pfb_slideshow", "/dev/fb0", tmpdir, "--time", "0"]):
                with unittest.mock.patch(
                        "fbk.framebuffer.kiosk.framebuffer_kiosk",
                        side_effect=_fake_kiosk,
                ):
                    with unittest.mock.patch(
                            "fbk.image.helper.display_image",
                            display_image_mock,
                    ):
                        with unittest.mock.patch(
                                "pfb.entrypoints.slideshow."
                                "_wait_for_navigation_or_timeout",
                                return_value="quit",
                        ):
                            with self.assertRaises(SystemExit) as ctx:
                                pfb.entrypoints.slideshow.main()
            self.assertEqual(ctx.exception.code, 0)
            display_image_mock.assert_called_once()
            mock_fb.clear.assert_called_once()

    def test_quit_restores_cursor_visibility(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            mock_fb = unittest.mock.MagicMock()
            with unittest.mock.patch("sys.argv", ["pfb_slideshow", "/dev/fb0", tmpdir, "--time", "0"]):
                with unittest.mock.patch(
                        "fbk.framebuffer.kiosk.framebuffer.linux_backend."
                        "LinuxFramebufferBackend",
                ):
                    with unittest.mock.patch(
                            "fbk.framebuffer.kiosk.framebuffer.fb.Framebuffer",
                            return_value=mock_fb,
                    ):
                        with unittest.mock.patch("fbk.image.helper.display_image"):
                            with unittest.mock.patch(
                                    "pfb.entrypoints.slideshow."
                                    "_wait_for_navigation_or_timeout",
                                    return_value="quit",
                            ):
                                with unittest.mock.patch(
                                        "fbk.framebuffer.kiosk.fbk.console.session."
                                        "choose_cursor_tty_fd",
                                        return_value=9,
                                ):
                                    with unittest.mock.patch(
                                            "fbk.framebuffer.kiosk.fbk.console.session."
                                            "set_tty_cursor_visible",
                                    ) as mock_vis:
                                        with unittest.mock.patch(
                                                "fbk.framebuffer.kiosk.fbk.console.session."
                                                "set_tty_console_blanking",
                                        ):
                                            with self.assertRaises(SystemExit) as ctx:
                                                pfb.entrypoints.slideshow.main()
            self.assertEqual(ctx.exception.code, 0)
            calls = mock_vis.call_args_list
            self.assertEqual(calls[0], unittest.mock.call(9, visible=False))
            self.assertEqual(calls[-1], unittest.mock.call(9, visible=True))

    def test_write_current_requires_mappings_filepath(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            output_filepath = str(pathlib.Path(tmpdir) / "current.txt")
            argv = [
                "pfb_slideshow",
                "/dev/fb0",
                tmpdir,
                "--write-current-to-filepath",
                output_filepath,
            ]
            with unittest.mock.patch("sys.argv", argv):
                with self.assertRaises(SystemExit) as context:
                    pfb.entrypoints.slideshow.main()
            self.assertNotEqual(context.exception.code, 0)

    def test_write_current_to_filepath_writes_mapped_name(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "current.jpg").touch()
            mappings_filepath = str(pathlib.Path(tmpdir) / "mappings.json")
            output_filepath = str(pathlib.Path(tmpdir) / "current.txt")
            with open(mappings_filepath, "w") as mappings_file:
                json.dump({"vacation.jpg": "current.jpg"}, mappings_file)
            self._run(
                tmpdir,
                extra_args=[
                    "--mappings-filepath",
                    mappings_filepath,
                    "--write-current-to-filepath",
                    output_filepath,
                ],
                max_displays=1,
            )
            with open(output_filepath) as output_file:
                self.assertEqual(output_file.read(), "vacation.jpg\n")

    def test_write_current_to_filepath_writes_empty_when_unmapped(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "other.jpg").touch()
            mappings_filepath = str(pathlib.Path(tmpdir) / "mappings.json")
            output_filepath = str(pathlib.Path(tmpdir) / "current.txt")
            with open(mappings_filepath, "w") as mappings_file:
                json.dump({"vacation.jpg": "current.jpg"}, mappings_file)
            self._run(
                tmpdir,
                extra_args=[
                    "--mappings-filepath",
                    mappings_filepath,
                    "--write-current-to-filepath",
                    output_filepath,
                ],
                max_displays=1,
            )
            with open(output_filepath) as output_file:
                self.assertEqual(output_file.read(), "\n")

    def test_write_current_not_updated_when_display_skipped(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (pathlib.Path(tmpdir) / "a.jpg").touch()
            (pathlib.Path(tmpdir) / "b.jpg").touch()
            mappings_filepath = str(pathlib.Path(tmpdir) / "mappings.json")
            output_filepath = str(pathlib.Path(tmpdir) / "current.txt")
            with open(mappings_filepath, "w") as mappings_file:
                json.dump({"first.jpg": "a.jpg", "second.jpg": "b.jpg"}, mappings_file)
            self._run(
                tmpdir,
                extra_args=[
                    "--mappings-filepath",
                    mappings_filepath,
                    "--write-current-to-filepath",
                    output_filepath,
                ],
                display_side_effects=[OSError("unreadable"), None],
                max_displays=2,
            )
            with open(output_filepath) as output_file:
                self.assertEqual(output_file.read(), "second.jpg\n")


if __name__ == "__main__":
    unittest.main()

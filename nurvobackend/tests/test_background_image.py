"""Background image generation: what is asked of the image model, and what comes back.

The image model is faked — these tests never call OpenAI.
"""

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import config
from prompts.background_image import build_background_image_prompt
from services import scenario_generator
from tests.test_no_credits import _scenario


def _fake_client(*, b64: str | None = "QUJD", error: Exception | None = None) -> SimpleNamespace:
    generate = AsyncMock()
    if error is not None:
        generate.side_effect = error
    else:
        generate.return_value = SimpleNamespace(data=[SimpleNamespace(b64_json=b64)])
    return SimpleNamespace(images=SimpleNamespace(generate=generate))


def _generate(client: SimpleNamespace) -> str | None:
    with patch.object(scenario_generator, "_client", client):
        return asyncio.run(scenario_generator._generate_background_image("a ward"))


class ImageSettingsTest(unittest.TestCase):
    def test_old_dalle_settings_are_gone(self) -> None:
        # Their values (1792x1024, standard) are rejected by the current image models,
        # so a leftover DALLE_* line in an old .env must not reach the request.
        for name in ("DALLE_MODEL", "DALLE_SIZE", "DALLE_QUALITY", "DALLE_TIMEOUT"):
            self.assertFalse(hasattr(config, name), name)

    def test_settings_are_values_the_gpt_image_models_accept(self) -> None:
        self.assertTrue(config.IMAGE_MODEL.startswith("gpt-image"), config.IMAGE_MODEL)
        self.assertIn(config.IMAGE_SIZE, {"1024x1024", "1536x1024", "1024x1536"})
        self.assertIn(config.IMAGE_QUALITY, {"low", "medium", "high", "auto"})


class BackgroundImageStoreTest(unittest.TestCase):
    """What the poll endpoint sees, and how many images the process keeps."""

    def setUp(self) -> None:
        for name, empty in (("_pending", set()), ("_image_results", {})):
            patcher = patch.object(scenario_generator, name, empty)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _store(self, session_id: str, result: str | None) -> None:
        scenario_generator._pending.add(session_id)
        with patch.object(
            scenario_generator, "_generate_background_image", AsyncMock(return_value=result)
        ):
            asyncio.run(scenario_generator._store_background_image(session_id, "a ward"))

    def test_pending_until_stored_then_ready_with_the_image(self) -> None:
        scenario_generator._pending.add("s1")
        self.assertEqual(scenario_generator.get_background_image_status("s1"), (True, None))
        self._store("s1", "data:image/jpeg;base64,QUJD")
        self.assertEqual(
            scenario_generator.get_background_image_status("s1"),
            (False, "data:image/jpeg;base64,QUJD"),
        )

    def test_failed_generation_is_ready_with_no_image_and_keeps_nothing(self) -> None:
        self._store("s1", None)
        self.assertEqual(scenario_generator.get_background_image_status("s1"), (False, None))
        self.assertEqual(scenario_generator._image_results, {})

    def test_only_the_newest_images_are_kept(self) -> None:
        # Each image is a few hundred KB; the process must not keep every one forever.
        with patch.object(scenario_generator, "_MAX_STORED_IMAGES", 2):
            for session_id in ("s1", "s2", "s3"):
                self._store(session_id, f"data:{session_id}")
        self.assertEqual(scenario_generator.get_background_image_status("s1"), (False, None))
        self.assertEqual(scenario_generator.get_background_image_status("s2"), (False, "data:s2"))
        self.assertEqual(scenario_generator.get_background_image_status("s3"), (False, "data:s3"))

    def test_the_scenario_being_played_is_described(self) -> None:
        generate = AsyncMock(return_value="data:image/jpeg;base64,QUJD")

        async def start_and_finish() -> None:
            scenario_generator.start_background_image("s1", _scenario())
            for _ in range(3):
                await asyncio.sleep(0)

        with patch.object(scenario_generator, "_generate_background_image", generate):
            asyncio.run(start_and_finish())

        generate.assert_awaited_once_with(build_background_image_prompt(_scenario()))
        self.assertEqual(
            scenario_generator.get_background_image_status("s1"), (False, "data:image/jpeg;base64,QUJD")
        )


class BackgroundImageRequestTest(unittest.TestCase):
    def test_request_uses_image_settings_and_asks_for_compressed_jpeg(self) -> None:
        client = _fake_client()
        with (
            patch.object(scenario_generator, "IMAGE_MODEL", "some-image-model"),
            patch.object(scenario_generator, "IMAGE_SIZE", "1536x1024"),
            patch.object(scenario_generator, "IMAGE_QUALITY", "medium"),
            patch.object(scenario_generator, "IMAGE_TIMEOUT", 45),
        ):
            _generate(client)

        kwargs = client.images.generate.await_args.kwargs
        self.assertEqual(kwargs["model"], "some-image-model")
        self.assertEqual(kwargs["size"], "1536x1024")
        self.assertEqual(kwargs["quality"], "medium")
        self.assertEqual(kwargs["timeout"], 45)
        self.assertEqual(kwargs["n"], 1)
        self.assertEqual(kwargs["output_format"], "jpeg")
        self.assertTrue(50 <= kwargs["output_compression"] < 100, kwargs["output_compression"])
        self.assertEqual(kwargs["prompt"], "a ward")
        # Retired with the DALL·E models; the current ones reject it.
        self.assertNotIn("response_format", kwargs)


class BackgroundImageResultTest(unittest.TestCase):
    def test_image_data_becomes_a_jpeg_data_url(self) -> None:
        self.assertEqual(_generate(_fake_client(b64="QUJD")), "data:image/jpeg;base64,QUJD")

    def test_missing_image_data_gives_none(self) -> None:
        self.assertIsNone(_generate(_fake_client(b64=None)))

    def test_empty_result_list_gives_none(self) -> None:
        client = _fake_client()
        client.images.generate.return_value = SimpleNamespace(data=[])
        self.assertIsNone(_generate(client))

    def test_model_failure_gives_none_instead_of_raising(self) -> None:
        self.assertIsNone(_generate(_fake_client(error=RuntimeError("model down"))))


if __name__ == "__main__":
    unittest.main()

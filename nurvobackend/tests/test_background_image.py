"""Background image generation: what is asked of the image model, and what comes back.

The image model is faked — these tests never call OpenAI.
"""

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import config
from services import scenario_generator


def _fake_client(*, b64: str | None = "QUJD", error: Exception | None = None) -> SimpleNamespace:
    generate = AsyncMock()
    if error is not None:
        generate.side_effect = error
    else:
        generate.return_value = SimpleNamespace(data=[SimpleNamespace(b64_json=b64)])
    return SimpleNamespace(images=SimpleNamespace(generate=generate))


def _generate(client: SimpleNamespace) -> str | None:
    with patch.object(scenario_generator, "_client", client):
        return asyncio.run(scenario_generator._generate_background_image())


class ImageSettingsTest(unittest.TestCase):
    def test_old_dalle_settings_are_gone(self) -> None:
        # Their values (1792x1024, standard) are rejected by the current image models,
        # so a leftover DALLE_* line in an old .env must not reach the request.
        for name in ("DALLE_MODEL", "DALLE_SIZE", "DALLE_QUALITY", "DALLE_TIMEOUT"):
            self.assertFalse(hasattr(config, name), name)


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
        self.assertLess(kwargs["output_compression"], 100)
        self.assertEqual(kwargs["prompt"], scenario_generator._BACKGROUND_PROMPT)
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

"""Vertex AI Image Generator using Gemini with Vertex AI.

This module provides a reusable class for generating images using Gemini
with Vertex AI support and uploading them to cloud storage.
"""

import asyncio
import logging
import uuid
from typing import Any, Dict, List, Optional, Tuple

import aiohttp

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]

AspectRatio = str  # "16:9", "9:16", "4:3", "1:1"
ImageSize = str  # "1K", "2K", "4K"


class VertexAIImageGenerator:
    """
    Generate images from text prompts using Gemini with Vertex AI support.

    This class provides a simple interface to generate images and upload
    them to cloud storage (GCS or other configured backends).

    Attributes:
        client: The Gemini client instance.
        location: GCP region for Vertex AI.
        model_id: Model ID to use for generation.

    Example:
        >>> generator = VertexAIImageGenerator(config={
        ...     "gcp_project_id": "my-project",
        ...     "vertex_ai_location": "us-central1",
        ... })
        >>> cdn_url, usage = await generator.generate_image(
        ...     prompt="A beautiful sunset over mountains"
        ... )
    """

    def __init__(
        self,
        config: Dict[str, Any],
        model_id: str = "gemini-2.5-flash-image",
        file_uploader: Optional[Any] = None,
    ):
        """Initialize the Vertex AI Image Generator.

        Args:
            config: Configuration dict containing:
                - gcp_project_id: GCP project ID (required for image generation)
                - vertex_ai_location: GCP region (default: "us-central1")
                - vertex_ai_service_account: Service account credentials dict (optional)
            model_id: The Gemini model ID to use for image generation.
            file_uploader: Optional file uploader instance with upload() method.
                If not provided, images will be returned as base64.
        """
        self.config = config
        self.model_id = model_id
        self.file_uploader = file_uploader

        self.project_id = config.get("gcp_project_id")
        self.location = config.get("vertex_ai_location", "us-central1")
        self.client = None
        self._initialized = False

    def _ensure_initialized(self) -> None:
        """Lazy initialization of the Gemini client."""
        if self._initialized:
            return

        if not self.project_id:
            raise ValueError(
                "gcp_project_id is required in config for image generation. "
                "Please provide: gcp_project_id, vertex_ai_location (optional), "
                "vertex_ai_service_account (optional)"
            )

        try:
            import google.auth.transport.requests
            from google import genai
            from google.oauth2.service_account import Credentials

            client_kwargs: dict = {
                "vertexai": True,
                "project": self.project_id,
                "location": self.location,
            }

            service_account = self.config.get("vertex_ai_service_account")
            if service_account:
                credentials = Credentials.from_service_account_info(
                    service_account,
                    scopes=SCOPES,
                )
                if not credentials.valid:
                    credentials.refresh(google.auth.transport.requests.Request())
                client_kwargs["credentials"] = credentials

            self.client = genai.Client(**client_kwargs)
            self._initialized = True
            logger.info(
                f"Initialized VertexAIImageGenerator with model: {self.model_id}, "
                f"project: {self.project_id}, location: {self.location}"
            )
        except ImportError as e:
            logger.error(f"Missing required dependency: {e}")
            raise ImportError(
                "google-genai and google-auth are required for VertexAIImageGenerator. "
                "Install with: pip install google-genai google-auth"
            ) from e
        except Exception as e:
            logger.error(f"Failed to initialize Gemini client: {e}")
            raise

    @staticmethod
    def _is_gcs_url(url: str) -> bool:
        """Check if URL is a Google Cloud Storage URI."""
        return url.strip().startswith("gs://")

    async def _download_reference_image(
        self, url: str, timeout: int = 60
    ) -> Tuple[bytes, str]:
        """Download image from a public HTTP/HTTPS URL.

        Args:
            url: Image URL to download.
            timeout: Request timeout in seconds.

        Returns:
            Tuple of (image_bytes, mime_type).
        """
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url, timeout=aiohttp.ClientTimeout(total=timeout)
            ) as response:
                response.raise_for_status()
                image_bytes = await response.read()

                content_type = response.headers.get("Content-Type", "")
                if content_type.startswith("image/"):
                    mime_type = content_type.split(";")[0].strip()
                else:
                    mime_type = "image/jpeg"

                logger.info(
                    f"Downloaded reference image from {url[:100]}, "
                    f"size: {len(image_bytes)} bytes, mime: {mime_type}"
                )
                return image_bytes, mime_type

    async def generate_image(
        self,
        prompt: str,
        aspect_ratio: AspectRatio = "16:9",
        image_size: ImageSize = "1K",
        reference_image_urls: Optional[List[str]] = None,
    ) -> Tuple[Optional[str], Dict[str, Any]]:
        """Generate an image from a text prompt and optionally reference images.

        Args:
            prompt: The text prompt describing the image to generate.
            aspect_ratio: Aspect ratio for the image.
                Options: "16:9" (widescreen), "9:16" (portrait),
                "4:3" (standard), "1:1" (square).
            image_size: Resolution for the generated image.
                Options: "1K", "2K", "4K".
            reference_image_urls: Optional list of URLs of reference images.

        Returns:
            A tuple of (cdn_url, usage_dict) where:
            - cdn_url: The CDN URL of the uploaded image, or None if failed
            - usage_dict: Token usage information
        """
        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty")

        all_reference_urls = reference_image_urls or []

        logger.info(
            f"Generating image with prompt: '{prompt[:100]}...'"
            f"{f' (with {len(all_reference_urls)} reference images)' if all_reference_urls else ''}"
        )

        usage = {
            "prompt_tokens": 0,
            "image_output_tokens": 0,
            "total_tokens": 0,
            "image_count": 0,
            "image_size": image_size,
            "model_id": self.model_id,
            "aspect_ratio": aspect_ratio,
        }

        self._ensure_initialized()

        try:
            from google.api_core.exceptions import ResourceExhausted
            from google.genai.types import GenerateContentConfig, ImageConfig, Part

            if all_reference_urls:
                contents = []

                gcs_urls = [u for u in all_reference_urls if self._is_gcs_url(u)]
                http_urls = [u for u in all_reference_urls if not self._is_gcs_url(u)]

                for url in gcs_urls:
                    mime_type = "image/jpeg"
                    if url.lower().endswith(".png"):
                        mime_type = "image/png"
                    elif url.lower().endswith(".webp"):
                        mime_type = "image/webp"
                    elif url.lower().endswith(".gif"):
                        mime_type = "image/gif"
                    contents.append(Part.from_uri(file_uri=url, mime_type=mime_type))

                if http_urls:
                    logger.info(f"Downloading {len(http_urls)} reference image(s)...")
                    download_results = await asyncio.gather(
                        *(self._download_reference_image(url) for url in http_urls),
                        return_exceptions=True,
                    )
                    for idx, result in enumerate(download_results):
                        if isinstance(result, Exception):
                            logger.warning(
                                f"Failed to download reference image from "
                                f"{http_urls[idx][:100]}: {result}. Skipping."
                            )
                            continue
                        image_bytes, mime_type = result
                        contents.append(
                            Part.from_bytes(data=image_bytes, mime_type=mime_type)
                        )

                contents.append(prompt)
                loaded_count = len(contents) - 1

                if loaded_count == 0:
                    logger.warning(
                        "All reference image loads failed. Proceeding with text-only."
                    )
                    contents = prompt
            else:
                contents = prompt

            async with self.client.aio as genai_async_client:
                response = await genai_async_client.models.generate_content(
                    model=self.model_id,
                    contents=contents,
                    config=GenerateContentConfig(
                        response_modalities=["TEXT", "IMAGE"],
                        candidate_count=1,
                        image_config=ImageConfig(
                            aspect_ratio=aspect_ratio, image_size=image_size
                        ),
                    ),
                )

                logger.info(
                    f"Image generation response - "
                    f"candidates: {len(response.candidates)}, "
                    f"finish_reason: {response.candidates[0].finish_reason}"
                )

                if hasattr(response, "usage_metadata") and response.usage_metadata:
                    usage["prompt_tokens"] = (
                        getattr(response.usage_metadata, "prompt_token_count", 0) or 0
                    )
                    usage["image_output_tokens"] = (
                        getattr(response.usage_metadata, "candidates_token_count", 0)
                        or 0
                    )
                    usage["total_tokens"] = (
                        getattr(response.usage_metadata, "total_token_count", 0) or 0
                    )

            for part in response.candidates[0].content.parts:
                if part.text:
                    logger.info(f"Generated text: {part.text}")

                elif part.inline_data:
                    image_data = part.inline_data.data
                    unique_id = uuid.uuid4().hex

                    if self.file_uploader:
                        cdn_image_link = await self.file_uploader.upload(
                            bytearray(image_data),
                            f"{unique_id}_image.png",
                            "image/png",
                            "inline",
                        )
                    else:
                        import base64

                        cdn_image_link = (
                            f"data:image/png;base64,{base64.b64encode(image_data).decode()}"
                        )

                    usage["image_count"] = 1
                    return cdn_image_link, usage

            return None, usage

        except ResourceExhausted as e:
            logger.error(
                f"RATE LIMITED: Image generation hit rate limit (429). Details: {e}",
                exc_info=True,
            )
            raise
        except Exception as e:
            logger.error(f"Error generating image: {e}", exc_info=True)
            raise

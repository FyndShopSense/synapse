"""Moodboard Chat Tools

Tools for the moodboard chat agent to generate and edit moodboard images.
Uses langchain_core.tools @tool decorator.
"""

import logging
from typing import Any, Dict, Optional

from langchain_core.tools import tool

logger = logging.getLogger(__name__)

MOODBOARD_GUARDRAIL_PROMPT = (
    "Create a high-quality, professional moodboard collage. "
    "STRICTLY FOLLOW THIS DESCRIPTION: {prompt}. "
    "DO NOT deviate from the details provided. "
    "CRITICAL TEXT REQUIREMENTS: If any text is mentioned in the description, "
    "it MUST be generated with PERFECT accuracy. "
    "All text must be clear, legible, properly spelled, and exactly as specified in the description. "
    "If any reference image provided and instructions regarding it, they must followed strictly."
)

EDIT_MOODBOARD_PROMPT = (
    "I'm providing a moodboard image that was previously generated. "
    "Apply this modification to that moodboard: {prompt}. "
    "Keep the overall layout and elements the same, only apply the requested change. "
    "The output MUST be a moodboard collage. "
    "CRITICAL TEXT REQUIREMENTS: If any text is mentioned, it MUST be generated with PERFECT accuracy."
)

REGENERATE_MOODBOARD_PROMPT = (
    "I'm providing a moodboard image that was previously generated. "
    "Create a NEW variation based on this concept: {prompt}. "
    "Use the reference image to understand the style and theme, but create a different composition and layout. "
    "Keep the core theme but explore new visual directions. "
    "The output MUST be a moodboard collage with unique arrangement. "
    "CRITICAL TEXT REQUIREMENTS: If any text is mentioned, it MUST be generated with PERFECT accuracy."
)


async def _generate_image_with_vertex(
    user_prompt: str,
    reference_urls: list[str],
    guardrailed_prompt: str,
    thread_meta: Dict[str, Any],
    config: Dict[str, Any],
    is_edit: bool = False,
) -> Dict[str, Any]:
    """Shared helper for image generation via VertexAI.

    Args:
        user_prompt: Original user prompt for logging/storage.
        reference_urls: List of reference image URLs.
        guardrailed_prompt: The formatted prompt to send to VertexAI.
        thread_meta: Thread metadata dict (mutated to store generated images).
        config: Configuration dict with GCP credentials.
        is_edit: Whether this is an edit operation.

    Returns:
        Dict with type, success, image_url/message.
    """
    from synapse.ai_genetic.utils.vertex_image_generator import VertexAIImageGenerator

    logger.info(
        f"{'Editing' if is_edit else 'Generating'} moodboard "
        f"with prompt: {user_prompt[:100]}... "
        f"using {len(reference_urls)} reference images"
    )

    model_id = config.get("vertex_ai_image_model", "gemini-2.5-flash-image")
    file_uploader = config.get("file_uploader")

    generator = VertexAIImageGenerator(
        config=config,
        model_id=model_id,
        file_uploader=file_uploader,
    )

    cdn_url, usage = await generator.generate_image(
        prompt=guardrailed_prompt,
        reference_image_urls=reference_urls,
        aspect_ratio="16:9",
        image_size="2K",
    )

    if cdn_url:
        generated_images = thread_meta.get("generated_images", [])
        generated_images.append({
            "url": cdn_url,
            "prompt": user_prompt,
        })
        thread_meta["generated_images"] = generated_images

        logger.info(
            f"Moodboard {'edited' if is_edit else 'generated'} successfully: {cdn_url}"
        )

        return {
            "type": "moodboard_image",
            "success": True,
            "image_url": cdn_url,
        }
    else:
        return {
            "type": "moodboard_image",
            "success": False,
            "message": f"Failed to {'edit' if is_edit else 'generate'} moodboard image. Please try again.",
        }


async def create_generate_moodboard_tool(
    config: Dict[str, Any],
    thread_meta: Optional[Dict[str, Any]] = None,
):
    """Create the generate moodboard tool with config and thread context.

    Args:
        config: Configuration dict with GCP credentials and settings.
        thread_meta: Thread metadata for tracking generated images.

    Returns:
        The generate_moodboard_image tool function.
    """
    if thread_meta is None:
        thread_meta = {}

    @tool("generate_moodboard_image")
    async def generate_moodboard_image_tool(
        user_prompt: str,
    ) -> Dict[str, Any]:
        """
        Generate a NEW moodboard image from user's description.

        Use this tool when:
        - Creating a fresh moodboard from scratch
        - User describes a new concept or theme
        - Starting a new moodboard direction
        - No previous moodboard exists to modify

        Parameters:
        - user_prompt: The user's description of the moodboard they want

        Returns a dict with:
        - type: "moodboard_image"
        - success: True/False
        - image_url: CDN URL of the generated image
        """
        try:
            reference_urls = list(thread_meta.get("images", []))
            guardrailed_prompt = MOODBOARD_GUARDRAIL_PROMPT.format(prompt=user_prompt)

            return await _generate_image_with_vertex(
                user_prompt=user_prompt,
                reference_urls=reference_urls,
                guardrailed_prompt=guardrailed_prompt,
                thread_meta=thread_meta,
                config=config,
                is_edit=False,
            )

        except Exception as e:
            logger.error(f"Error generating moodboard image: {e}", exc_info=True)
            return {
                "type": "moodboard_image",
                "success": False,
                "message": f"Failed to generate moodboard: {str(e)}",
                "error": str(e),
            }

    return generate_moodboard_image_tool


async def create_edit_moodboard_tool(
    config: Dict[str, Any],
    thread_meta: Optional[Dict[str, Any]] = None,
):
    """Create the edit moodboard tool with config and thread context.

    Args:
        config: Configuration dict with GCP credentials and settings.
        thread_meta: Thread metadata for tracking generated images.

    Returns:
        The edit_moodboard_image tool function.
    """
    if thread_meta is None:
        thread_meta = {}

    @tool("edit_moodboard_image")
    async def edit_moodboard_image_tool(
        user_prompt: str,
        is_regenerate: bool = False,
    ) -> Dict[str, Any]:
        """
        Edit or regenerate the previously generated moodboard image.

        Use this tool when:
        - User says "regenerate", "redo", "try again"
        - User wants to modify: "add X", "remove Y", "change Z", "make it more..."
        - User references "this", "it", "the moodboard", "the image"
        - Any refinement of an existing moodboard

        IMPORTANT: Only use this if a moodboard was previously generated in this session.

        Parameters:
        - user_prompt: The modification or regeneration request
        - is_regenerate: Set to True when user wants a fresh variation of the same concept
          (e.g., "regenerate", "try again", "give me another version", "redo this",
          "create a new variation", "make it different"). Set to False for specific
          modifications (e.g., "add more red", "remove the text", "make it darker").

        Returns a dict with:
        - type: "moodboard_image"
        - success: True/False
        - image_url: CDN URL of the edited image
        """
        try:
            generated_images = thread_meta.get("generated_images", [])

            if not generated_images:
                return {
                    "type": "moodboard_image",
                    "success": False,
                    "message": "No previous moodboard found to edit. Use generate_moodboard_image to create a new one first.",
                }

            last_generated = generated_images[-1]
            last_generated_url = last_generated.get("url")
            if not last_generated_url:
                return {
                    "type": "moodboard_image",
                    "success": False,
                    "message": "Previous moodboard URL not found. Use generate_moodboard_image to create a new one.",
                }

            reference_urls = list(thread_meta.get("images", []))

            if last_generated_url not in reference_urls:
                reference_urls.append(last_generated_url)

            if is_regenerate:
                original_prompt = last_generated.get("prompt", user_prompt)
                guardrailed_prompt = REGENERATE_MOODBOARD_PROMPT.format(
                    prompt=original_prompt
                )
            else:
                guardrailed_prompt = EDIT_MOODBOARD_PROMPT.format(prompt=user_prompt)

            return await _generate_image_with_vertex(
                user_prompt=user_prompt,
                reference_urls=reference_urls,
                guardrailed_prompt=guardrailed_prompt,
                thread_meta=thread_meta,
                config=config,
                is_edit=True,
            )

        except Exception as e:
            logger.error(f"Error editing moodboard image: {e}", exc_info=True)
            return {
                "type": "moodboard_image",
                "success": False,
                "message": f"Failed to edit moodboard: {str(e)}",
                "error": str(e),
            }

    return edit_moodboard_image_tool

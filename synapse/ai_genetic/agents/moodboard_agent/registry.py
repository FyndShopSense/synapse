"""Tool registry for moodboard agent with response formats for streaming UI."""

import random

tools = {
    "generate_moodboard_image": {
        "name": "Moodboard Generator",
        "description": "Generates a new moodboard image from a text description",
        "response_format": {
            "message": {
                "action": "Generating",
                "param": "moodboard"
            },
            "name": "generate_moodboard_image",
            "type": "toolUsed",
            "tip": random.choice([
                "Crafting a visual story from your creative vision",
                "Bringing your moodboard concept to life with AI imagery",
                "Transforming your description into a stunning visual collage",
                "Creating a moodboard that captures the essence of your idea"
            ]),
            "detail": {
                "content": "$content",
                "contentType": "json"
            }
        }
    },
    "edit_moodboard_image": {
        "name": "Moodboard Editor",
        "description": "Edits or regenerates an existing moodboard image",
        "response_format": {
            "message": {
                "action": "Editing",
                "param": "moodboard"
            },
            "name": "edit_moodboard_image",
            "type": "toolUsed",
            "tip": random.choice([
                "Refining your moodboard with the requested changes",
                "Applying your modifications to create an updated vision",
                "Regenerating the moodboard with fresh creative direction",
                "Transforming the existing moodboard to match your vision"
            ]),
            "detail": {
                "content": "$content",
                "contentType": "json"
            }
        }
    }
}

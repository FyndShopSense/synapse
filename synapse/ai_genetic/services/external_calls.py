import json

import aiohttp

from synapse.ai_genetic.core.logging import get_logger, log_api_call, log_error


async def fetch_kb_credentials(kb_id: int, kb_config: dict) -> tuple[dict, list]:
    """
    Fetch knowledge base credentials from the Almanac API.
    
    Args:
        kb_id: Knowledge base ID
        kb_config: Knowledge base configuration
        
    Returns:
        Tuple of (credentials, datasets_filter)
        
    Raises:
        Exception: If the API request fails
    """
    logger = get_logger("ai_genetic.services.external_calls")

    url = f"{kb_config.get('almanac_base_url', '')}/v1.0/kb/{kb_id}"

    logger.info("Fetching knowledge base credentials",
                kb_id=kb_id,
                url=url,
                user_id=kb_config.get("user_id"))

    payload = {
        "team_id": None,
        "user_id": kb_config.get("user_id", ""),
        "org_id": None
    }

    headers = {
        "Content-Type": "application/json"
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, headers=headers) as response:
                # Log API call details
                log_api_call(
                    method="POST",
                    endpoint=f"/v1.0/kb/{kb_id}",
                    status_code=response.status,
                    logger_name="ai_genetic.services.external_calls"
                )

                if response.status != 200:
                    error_msg = f"Failed to fetch knowledge base details (status: {response.status})"
                    logger.error("Knowledge base fetch failed",
                                 kb_id=kb_id,
                                 response_text=await response.text(),
                                 status_code=response.status,
                                 url=url)
                    log_error(error_msg, logger_name="ai_genetic.services.external_calls")
                    raise Exception(error_msg)

                response_json = await response.json()
                kb_data = response_json.get("data", {})

                settings_raw = kb_data.get("settings_json", {})
                if isinstance(settings_raw, str):
                    settings = json.loads(settings_raw)
                else:
                    settings = settings_raw

                credentials = settings.get("credentials", {})
                datasets_filter = settings.get("database_name", [])

                logger.info("Successfully fetched knowledge base credentials",
                            kb_id=kb_id,
                            has_credentials=json.dumps(credentials),
                            datasets_count=len(datasets_filter) if isinstance(datasets_filter, list) else 0)

                return credentials, datasets_filter

    except aiohttp.ClientError as e:
        error_msg = f"Network error while fetching knowledge base credentials: {str(e)}"
        logger.error("Network error during knowledge base fetch",
                     kb_id=kb_id,
                     error=str(e),
                     error_type=type(e).__name__)
        log_error(error_msg, error=e, logger_name="ai_genetic.services.external_calls")
        raise Exception(error_msg)
    except json.JSONDecodeError as e:
        error_msg = f"Invalid JSON response from knowledge base API: {str(e)}"
        logger.error("JSON decode error during knowledge base fetch",
                     kb_id=kb_id,
                     error=str(e),
                     error_type=type(e).__name__)
        log_error(error_msg, error=e, logger_name="ai_genetic.services.external_calls")
        raise Exception(error_msg)
    except Exception as e:
        error_msg = f"Unexpected error while fetching knowledge base credentials: {str(e)}"
        logger.error("Unexpected error during knowledge base fetch",
                     kb_id=kb_id,
                     error=str(e),
                     error_type=type(e).__name__)
        log_error(error_msg, error=e, logger_name="ai_genetic.services.external_calls")
        raise

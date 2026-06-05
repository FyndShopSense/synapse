# Error Handling

Synapse provides a comprehensive exception hierarchy for handling errors across all operations.

## Exception Hierarchy

All Synapse exceptions inherit from `SynapseError`:

```
SynapseError (base)
├── ModelError
│   ├── ModelNotFoundError
│   ├── ModelProviderNotFoundError
│   └── ModelInitializationError
├── APIKeyError
│   ├── APIKeyMissingError
│   ├── APIKeyInvalidError
│   └── APIKeyRateLimitedError
├── LLMError
│   ├── LLMTimeoutError
│   ├── LLMRateLimitedError
│   ├── ContextLengthExceededError
│   ├── ContentFilterError
│   └── LLMInvalidRequestError
├── InfrastructureError
│   ├── RedisError
│   │   ├── RedisUnavailableError
│   │   ├── RedisConnectionError
│   │   └── RedisURLMissingError
│   ├── TemporalError
│   │   ├── TemporalUnavailableError
│   │   ├── TemporalConnectionError
│   │   ├── TemporalHostMissingError
│   │   └── TemporalWorkflowError
│   └── DatabaseError
│       ├── DatabaseConnectionError
│       └── DatabaseURLMissingError
├── AgentError
│   ├── AgentNotFoundError
│   ├── OrchestratorNotFoundError
│   ├── AgentInitializationError
│   └── AgentExecutionError
├── ValidationError
│   ├── PayloadInvalidError
│   ├── PayloadSchemaMismatchError
│   └── RequiredFieldMissingError
├── ConfigError
│   ├── ConfigMissingError
│   └── ConfigInvalidError
├── MCPError
│   ├── MCPConnectionError
│   ├── MCPServerUnavailableError
│   └── MCPToolError
└── StreamingError
    ├── StreamingTimeoutError
    └── StreamingInterruptedError
```

## Error Codes

Each exception has an associated `ErrorCode` enum value:

```python
from synapse.core import ErrorCode

# Model errors
ErrorCode.MODEL_NOT_FOUND
ErrorCode.MODEL_PROVIDER_NOT_FOUND

# API key errors
ErrorCode.API_KEY_MISSING
ErrorCode.API_KEY_INVALID
ErrorCode.API_KEY_RATE_LIMITED

# LLM errors
ErrorCode.LLM_CONTEXT_LENGTH_EXCEEDED
ErrorCode.LLM_RATE_LIMITED
ErrorCode.LLM_TIMEOUT

# Infrastructure errors
ErrorCode.REDIS_UNAVAILABLE
ErrorCode.TEMPORAL_UNAVAILABLE
ErrorCode.DATABASE_ERROR

# etc...
```

## Basic Usage

### Catching Specific Errors

```python
from synapse.core import (
    SynapseError,
    ModelNotFoundError,
    APIKeyMissingError,
    ContextLengthExceededError,
    RedisUnavailableError,
)

try:
    async for event in service.stream_chat(question, user_data):
        yield event
except ModelNotFoundError as e:
    # Handle unknown model
    print(f"Model error: {e.message}")
    print(f"Details: {e.details}")  # {"model_name": "...", ...}
except APIKeyMissingError as e:
    # Handle missing API key
    print(f"Missing key for: {e.details['provider']}")
except ContextLengthExceededError as e:
    # Handle context too long
    print(f"Token count: {e.details.get('token_count')}")
    print(f"Max tokens: {e.details.get('max_tokens')}")
except RedisUnavailableError as e:
    # Handle Redis down
    print(f"Redis unavailable: {e.message}")
except SynapseError as e:
    # Catch-all for any Synapse error
    print(f"Error [{e.code}]: {e.message}")
```

### Converting to API Response

```python
from synapse.core import SynapseError

try:
    result = await service.invoke_chat(question, user_data)
except SynapseError as e:
    return JSONResponse(
        status_code=e.http_status,
        content=e.to_dict()
    )
    # Returns:
    # {
    #     "error": True,
    #     "code": "MODEL_NOT_FOUND",
    #     "message": "Model 'gpt-99' not found...",
    #     "details": {"model_name": "gpt-99"}
    # }
```

### Converting to Stream Event

```python
from synapse.core import SynapseError

try:
    async for event in service.stream_chat(question, user_data):
        yield event
except SynapseError as e:
    yield e.to_stream_event()
    # Returns:
    # x-token-...: {"type": "error", "code": "MODEL_NOT_FOUND", "content": "..."}
```

## ErrorHandler Utility

### Context Manager

```python
from synapse.core import ErrorHandler

async def my_endpoint():
    with ErrorHandler() as handler:
        result = await risky_operation()
    
    if handler.error:
        return JSONResponse(
            status_code=500,
            content=handler.response()
        )
    
    return result
```

### Decorator

```python
from synapse.core import ErrorHandler

@ErrorHandler.wrap
async def my_function(data):
    # If this raises, returns error dict instead
    return await process(data)

result = await my_function(data)
if result.get("error"):
    # Handle error
    print(result["message"])
```

### Streaming Error Handler

```python
from synapse.core import ErrorHandler

async def stream_endpoint():
    with ErrorHandler() as handler:
        async for event in service.stream_chat(question, user_data):
            yield event
    
    if handler.error:
        yield handler.stream_event()
```

## Custom Error Handlers

Register custom handlers for specific exception types:

```python
from synapse.core import register_error_handler, SynapseError

# Define custom exception
class MyCustomError(SynapseError):
    def __init__(self, message: str):
        super().__init__(
            message,
            code=ErrorCode.UNKNOWN_ERROR,
            http_status=400,
        )

# Register handler
@register_error_handler(MyCustomError)
def handle_my_error(error: MyCustomError) -> dict:
    return {
        "error": True,
        "code": "MY_CUSTOM_ERROR",
        "message": str(error),
        "details": {"custom": "data"},
    }

# Now handle_error() uses your handler
from synapse.core import handle_error

try:
    raise MyCustomError("Something went wrong")
except Exception as e:
    response = handle_error(e)
    # Uses your registered handler
```

## Wrapping LLM Provider Errors

Use `wrap_llm_error` to convert provider-specific errors from OpenAI, Anthropic, and Vertex AI:

```python
from synapse.core import wrap_llm_error

try:
    response = await openai_client.chat(...)
except Exception as e:
    # Converts OpenAI/Anthropic/Vertex errors to Synapse errors
    synapse_error = wrap_llm_error(e, model_name="gpt-4o", provider="openai")
    raise synapse_error
```

### Supported SDK Exception Types

The function first checks the exception **type name** (most reliable):

| SDK Exception Type | Synapse Error |
|--------------------|---------------|
| `NotFoundError` | `ModelNotFoundError` |
| `RateLimitError` | `LLMRateLimitedError` |
| `AuthenticationError` | `APIKeyInvalidError` |
| `PermissionDeniedError` | `APIKeyInvalidError` |
| `APITimeoutError` | `LLMTimeoutError` |
| `BadRequestError` | `LLMInvalidRequestError` |
| `ContentFilterFinishReasonError` | `ContentFilterError` |
| `LengthFinishReasonError` | `ContextLengthExceededError` |

### Error Message Pattern Matching

If the exception type doesn't match, it falls back to message pattern matching:

| Pattern | Synapse Error |
|---------|---------------|
| "rate limit", "429", "resource exhausted" | `LLMRateLimitedError` |
| "context length", "token limit", "max_tokens" | `ContextLengthExceededError` |
| "api key", "authentication", "401", "403" | `APIKeyInvalidError` |
| "invalid x-api-key", "permission denied" | `APIKeyInvalidError` |
| "content filter", "safety", "blocked" | `ContentFilterError` |
| "timeout", "deadline exceeded" | `LLMTimeoutError` |
| "not found", "does not exist", "404" | `ModelNotFoundError` |
| "invalid model", "unknown model" | `ModelNotFoundError` |
| "Publisher Model...was not found" (Vertex AI) | `ModelNotFoundError` |
| "invalid request", "400" | `LLMInvalidRequestError` |

### Provider-Specific Examples

**OpenAI:**
```python
# openai.NotFoundError -> ModelNotFoundError
# "The model `gpt-99` does not exist" -> ModelNotFoundError

# openai.RateLimitError -> LLMRateLimitedError
# openai.AuthenticationError -> APIKeyInvalidError
```

**Anthropic:**
```python
# anthropic.NotFoundError -> ModelNotFoundError
# anthropic.RateLimitError -> LLMRateLimitedError
# anthropic.AuthenticationError -> APIKeyInvalidError
# "invalid x-api-key" -> APIKeyInvalidError
```

**Anthropic Vertex AI:**
```python
# NotFoundError with "Publisher Model...was not found" -> ModelNotFoundError
# "permission denied" -> APIKeyInvalidError
# "resource exhausted" -> LLMRateLimitedError
```

### Automatic Detection

Synapse automatically wraps errors in streaming - you don't need to call `wrap_llm_error` manually:

```python
# Errors are automatically wrapped and streamed as:
{
    "type": "error",
    "name": "MODEL_NOT_FOUND",
    "content": "Model 'gpt-99' not found for provider 'openai'...",
    "details": {"model_name": "gpt-99", "provider": "openai"}
}
```

# Automatically detects:
# - Rate limit errors -> LLMRateLimitedError
# - Context length errors -> ContextLengthExceededError
# - Auth errors -> APIKeyInvalidError
# - Timeout errors -> LLMTimeoutError
# - Content filter errors -> ContentFilterError
```

## Error Details by Type

### Model Errors

```python
ModelNotFoundError("gpt-99")
# code: MODEL_NOT_FOUND
# message: "Model 'gpt-99' not found. Please check the model name..."
# details: {"model_name": "gpt-99"}
# http_status: 400

ModelProviderNotFoundError("invalid-provider")
# code: MODEL_PROVIDER_NOT_FOUND
# message: "Model provider 'invalid-provider' not found..."
# details: {"supported_providers": ["openai", "anthropic", "anthropic-vertex"]}
# http_status: 400
```

### API Key Errors

```python
APIKeyMissingError("openai")
# code: API_KEY_MISSING
# message: "API key for 'openai' is missing..."
# details: {"provider": "openai"}
# http_status: 401

APIKeyRateLimitedError("openai", retry_after=60)
# code: API_KEY_RATE_LIMITED
# message: "Rate limit exceeded for 'openai'. Retry after 60 seconds."
# details: {"provider": "openai", "retry_after": 60}
# http_status: 429
```

### LLM Errors

```python
ContextLengthExceededError("gpt-4o", token_count=150000, max_tokens=128000)
# code: LLM_CONTEXT_LENGTH_EXCEEDED
# message: "Context length exceeded for model 'gpt-4o'. Input has 150000 tokens, max is 128000."
# details: {"model_name": "gpt-4o", "token_count": 150000, "max_tokens": 128000}
# http_status: 400

LLMTimeoutError("gpt-4o", timeout_seconds=30)
# code: LLM_TIMEOUT
# message: "Request to model 'gpt-4o' timed out after 30 seconds"
# details: {"model_name": "gpt-4o", "timeout_seconds": 30}
# http_status: 504
```

### Infrastructure Errors

```python
RedisURLMissingError()
# code: REDIS_UNAVAILABLE
# message: "Redis URL is required for background streaming..."
# http_status: 500

TemporalConnectionError("localhost:7233", "Connection refused")
# code: TEMPORAL_CONNECTION_ERROR
# message: "Failed to connect to Temporal at localhost:7233: Connection refused"
# http_status: 503
```

### Agent Errors

```python
AgentNotFoundError("unknown_agent", available_agents=["utility_agent", "moodboard_agent"])
# code: AGENT_NOT_FOUND
# message: "Agent 'unknown_agent' not found. Available agents: utility_agent, moodboard_agent"
# details: {"agent_name": "unknown_agent", "available_agents": [...]}
# http_status: 400
```

### Validation Errors

```python
RequiredFieldMissingError("message")
# code: REQUIRED_FIELD_MISSING
# message: "Required field 'message' is missing"
# details: {"field": "message"}
# http_status: 422

PayloadSchemaMismatchError(errors=[{"loc": ["message"], "msg": "field required"}])
# code: PAYLOAD_SCHEMA_MISMATCH
# message: "Request payload doesn't match expected schema"
# details: {"validation_errors": [...]}
# http_status: 422
```

## FastAPI Integration

```python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from synapse.core import SynapseError, handle_error

app = FastAPI()

@app.exception_handler(SynapseError)
async def synapse_error_handler(request: Request, exc: SynapseError):
    return JSONResponse(
        status_code=exc.http_status,
        content=exc.to_dict()
    )

@app.exception_handler(Exception)
async def generic_error_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content=handle_error(exc)
    )
```

## Flask Integration

```python
from flask import Flask, jsonify
from synapse.core import SynapseError, handle_error

app = Flask(__name__)

@app.errorhandler(SynapseError)
def handle_synapse_error(error):
    response = jsonify(error.to_dict())
    response.status_code = error.http_status
    return response

@app.errorhandler(Exception)
def handle_generic_error(error):
    response = jsonify(handle_error(error))
    response.status_code = 500
    return response
```

## Best Practices

1. **Catch specific exceptions** - Don't just catch `SynapseError`, handle specific cases
2. **Use error codes** - Use `error.code` for programmatic handling
3. **Log with details** - Include `error.details` in logs for debugging
4. **Return appropriate HTTP status** - Use `error.http_status` for API responses
5. **Register custom handlers** - Extend the system for your own exceptions
6. **Wrap external errors** - Use `wrap_llm_error` for LLM provider errors

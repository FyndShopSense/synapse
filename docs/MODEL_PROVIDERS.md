# Model Providers

Synapse supports multiple LLM providers. You can use any model by specifying the model name and provider.

## Supported Providers

| Provider | Value | Description |
|----------|-------|-------------|
| OpenAI | `openai` | GPT-4, GPT-4o, etc. |
| Anthropic | `anthropic` | Claude models via direct API |
| Anthropic Vertex | `anthropic-vertex` | Claude models via Google Cloud Vertex AI |

## Usage

### Auto-Detection (Known Models)

For well-known models, the provider is auto-detected:

```python
QuestionSchema(
    message="Hello!",
    model="gpt-4o",      # Auto-detected as OpenAI
    ...
)

QuestionSchema(
    message="Hello!",
    model="claude-3-5-sonnet-20240620",  # Auto-detected as Anthropic
    ...
)
```

### Explicit Provider (New/Unknown Models)

For new or unknown models, specify the provider explicitly:

```python
QuestionSchema(
    message="Hello!",
    model="gpt-5-preview",      # New model
    model_provider="openai",    # Required for unknown models
    ...
)

QuestionSchema(
    message="Hello!",
    model="claude-opus-4-8",
    model_provider="anthropic-vertex",  # Use Vertex AI
    ...
)
```

## OpenAI Configuration

```python
# API configuration
agent_config = {
    "model_name": "gpt-4o",
    "openai_api_key": "sk-...",
}

# Or via environment
# OPENAI_API_KEY=sk-...
```

### Supported OpenAI Models

- `gpt-4o` - Latest GPT-4 Omni
- `gpt-4o-mini` - Smaller, faster GPT-4
- `gpt-4-turbo` - GPT-4 Turbo
- `gpt-4` - Original GPT-4
- `gpt-3.5-turbo` - GPT-3.5
- Any new OpenAI model with `model_provider="openai"`

## Anthropic Configuration

### Direct API

```python
agent_config = {
    "model_name": "claude-3-5-sonnet-20240620",
    "model_provider": "anthropic",  # Optional for known models
    "anthropic_api_key": "sk-ant-...",
}
```

### Vertex AI

```python
agent_config = {
    "model_name": "claude-3-5-sonnet@20240620",
    "model_provider": "anthropic-vertex",
    "gcp_project_id": "your-project-id",
    "cloud_ml_region": "us-east5",  # or europe-west1
}
```

### Supported Anthropic Models

- `claude-3-5-sonnet-20240620` - Claude 3.5 Sonnet
- `claude-3-opus-20240229` - Claude 3 Opus
- `claude-3-sonnet-20240229` - Claude 3 Sonnet
- `claude-3-haiku-20240307` - Claude 3 Haiku
- Any new Claude model with explicit provider

## Direct LLM Mode

Bypass agents and call the LLM directly:

```python
QuestionSchema(
    message="What is 2+2?",
    model="gpt-4o-mini",
    direct_llm=True,  # Skip agent, call LLM directly
    ...
)
```

Benefits:
- Lower latency (no agent overhead)
- Simpler for basic Q&A
- Uses `supervisor_streaming` event type

## ModelManager API

For programmatic use:

```python
from synapse.ai_genetic.services import ModelManager, ModelProvider

manager = ModelManager(
    openai_api_key="sk-...",
    anthropic_api_key="sk-ant-...",
    gcp_project_id="my-project",
    cloud_ml_region="us-east5",
)

# Auto-detect provider
model = manager.get_model("gpt-4o")

# Explicit provider
model = manager.get_model("gpt-5-preview", provider=ModelProvider.OPENAI)
model = manager.get_model("claude-opus-4-8", provider="anthropic-vertex")
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `OPENAI_API_KEY` | OpenAI API key |
| `ANTHROPIC_API_KEY` | Anthropic API key |
| `GCP_PROJECT_ID` | Google Cloud project for Vertex AI |
| `CLOUD_ML_REGION` | GCP region (us-east5, europe-west1) |

## Adding New Models

You don't need to modify Synapse to use new models. Just specify:

```python
QuestionSchema(
    model="new-model-name",
    model_provider="openai",  # or anthropic, anthropic-vertex
    ...
)
```

The `model_provider` is only required for models not in the auto-detection list.

## Error Handling

```python
# Invalid provider
QuestionSchema(model="gpt-4o", model_provider="invalid")
# Raises: ValueError("Unknown provider: invalid")

# Unknown model without provider
QuestionSchema(model="unknown-model-xyz")
# Raises: ValueError("Model 'unknown-model-xyz' requires explicit provider")
```

## Best Practices

1. **Use latest models** - Specify exact model versions for reproducibility
2. **Environment variables** - Store API keys in env vars, not code
3. **Fallback handling** - Have fallback logic for API failures
4. **Rate limiting** - Implement rate limiting for production
5. **Cost monitoring** - Track token usage per model

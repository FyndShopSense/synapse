"""Tool registry for utility agent with response formats for streaming UI."""

tools = {
    "calculate": {
        "name": "Calculator",
        "description": "Performs basic math calculations",
        "response_format": {
            "message": {
                "action": "Calculating",
                "param": "$operation"
            },
            "name": "calculate",
            "type": "toolUsed",
            "tip": "Crunching the numbers for you",
            "detail": {
                "content": "$content",
                "contentType": "json"
            }
        }
    },
    "get_weather": {
        "name": "Weather Lookup",
        "description": "Gets current weather for a city",
        "response_format": {
            "message": {
                "action": "Checking weather",
                "param": "$city"
            },
            "name": "get_weather",
            "type": "toolUsed",
            "tip": "Looking up the current weather conditions",
            "detail": {
                "content": "$content",
                "contentType": "json"
            }
        }
    }
}

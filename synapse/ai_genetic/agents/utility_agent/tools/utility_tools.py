"""Utility Tools

Simple tools for testing the agent framework.
"""

import logging
import random
from typing import Any, Dict

from langchain_core.tools import tool

logger = logging.getLogger(__name__)


async def create_calculator_tool():
    """Create a calculator tool for basic math operations."""

    @tool("calculate")
    async def calculate_tool(
        operation: str,
        num1: float,
        num2: float,
    ) -> Dict[str, Any]:
        """
        Perform basic math calculations.

        Use this tool when the user asks to calculate, compute, or do math.

        Parameters:
        - operation: The math operation to perform. One of: add, subtract, multiply, divide
        - num1: First number
        - num2: Second number

        Returns a dict with:
        - success: True/False
        - result: The calculated result
        - expression: The expression that was evaluated
        """
        try:
            operation = operation.lower().strip()

            if operation in ["add", "plus", "+"]:
                result = num1 + num2
                op_symbol = "+"
            elif operation in ["subtract", "minus", "-"]:
                result = num1 - num2
                op_symbol = "-"
            elif operation in ["multiply", "times", "*", "x"]:
                result = num1 * num2
                op_symbol = "*"
            elif operation in ["divide", "/"]:
                if num2 == 0:
                    return {
                        "success": False,
                        "error": "Cannot divide by zero",
                    }
                result = num1 / num2
                op_symbol = "/"
            else:
                return {
                    "success": False,
                    "error": f"Unknown operation: {operation}. Use add, subtract, multiply, or divide.",
                }

            expression = f"{num1} {op_symbol} {num2} = {result}"
            logger.info(f"Calculator: {expression}")

            return {
                "success": True,
                "result": result,
                "expression": expression,
            }

        except Exception as e:
            logger.error(f"Calculator error: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
            }

    return calculate_tool


async def create_weather_tool():
    """Create a mock weather tool that returns simulated weather data."""

    @tool("get_weather")
    async def get_weather_tool(
        city: str,
    ) -> Dict[str, Any]:
        """
        Get current weather for a city.

        Use this tool when the user asks about weather, temperature, or conditions for a location.

        Parameters:
        - city: The city name to get weather for

        Returns a dict with:
        - success: True/False
        - city: The city name
        - temperature: Temperature in Celsius
        - condition: Weather condition (sunny, cloudy, rainy, etc.)
        - humidity: Humidity percentage
        """
        try:
            city = city.strip().title()

            # Simulated weather data
            conditions = ["Sunny", "Partly Cloudy", "Cloudy", "Rainy", "Windy", "Clear"]

            # Generate consistent but varied data based on city name
            city_hash = sum(ord(c) for c in city.lower())
            temp = 15 + (city_hash % 20)  # 15-35 range
            humidity = 40 + (city_hash % 40)  # 40-80 range
            condition = conditions[city_hash % len(conditions)]

            logger.info(f"Weather lookup for {city}: {temp}C, {condition}")

            return {
                "success": True,
                "city": city,
                "temperature": temp,
                "temperature_unit": "Celsius",
                "condition": condition,
                "humidity": humidity,
                "humidity_unit": "%",
            }

        except Exception as e:
            logger.error(f"Weather error: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
            }

    return get_weather_tool

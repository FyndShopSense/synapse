import asyncio
import csv
import io

def _sync_generate_csv(data: list[dict]) -> bytearray:
    if not data:
        return bytearray("No data available", "utf-8")

    output = io.BytesIO()
    wrapper = io.TextIOWrapper(output, encoding="utf-8", newline="", write_through=True)
    writer = csv.DictWriter(wrapper, fieldnames=data[0].keys(), quoting=csv.QUOTE_MINIMAL)
    writer.writeheader()
    writer.writerows(data)
    wrapper.flush()
    return bytearray(output.getvalue())

async def generate_csv_bytearray(data: list[dict]) -> bytearray:
    return await asyncio.to_thread(_sync_generate_csv, data)


"""Gateway SSE framing, shared by local and standalone HTTP clients."""
import json


async def events(response):
    name, data, size = "", [], 0
    async for line in response.aiter_lines():
        size += len(line)
        if size > 65536:
            raise ValueError("Oversized SSE frame")
        if not line:
            if data:
                obj = json.loads("\n".join(data))
                if not isinstance(obj, dict):
                    raise ValueError("Invalid event")
                yield name, obj
            name, data, size = "", [], 0
        elif line.startswith("event:"):
            name = line[6:].strip()
        elif line.startswith("data:"):
            data.append(line[5:].lstrip())
    if data or name:
        raise ValueError("Incomplete SSE frame")

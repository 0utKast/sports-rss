import asyncio
from app.discovery import discover_and_merge


async def main():
    result = await discover_and_merge()
    print(result)


if __name__ == "__main__":
    asyncio.run(main())

import asyncio
import trendcraft_api

async def main():
    print("BEFORE LIFESPAN")

    async with trendcraft_api.lifespan(trendcraft_api.app):
        print("INSIDE LIFESPAN")

    print("AFTER LIFESPAN")

asyncio.run(main())

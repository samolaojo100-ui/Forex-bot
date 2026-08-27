import asyncio
import os
import asyncpg
from dotenv import load_dotenv

load_dotenv()

async def main():
    u = os.getenv("DATABASE_URL")

    print("CREATE POOL START")

    pool = await asyncpg.create_pool(
        u,
        min_size=1,
        max_size=5,
        timeout=10,
    )

    print("CREATE POOL OK")

    await pool.close()

    print("POOL CLOSED")

asyncio.run(main())

import asyncio
import os
import socket

import asyncpg
from dotenv import load_dotenv


load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()


async def main():
    print("DATABASE_URL loaded:", bool(DATABASE_URL))

    host = "switchyard.proxy.rlwy.net"
    port = 25274

    print("\nDNS:")
    try:
        results = socket.getaddrinfo(host, port)
        for result in results:
            print(result)
    except Exception as exc:
        print("DNS ERROR:", repr(exc))

    print("\nTCP:")
    try:
        reader, writer = await asyncio.open_connection(host, port)
        print("TCP CONNECTED")
        writer.close()
        await writer.wait_closed()
    except Exception as exc:
        print("TCP ERROR:", repr(exc))

    print("\nASYNCPG:")
    try:
        conn = await asyncpg.connect(
            DATABASE_URL,
            timeout=15,
        )

        print("ASYNCPG CONNECTED")

        version = await conn.fetchval(
            "SELECT version()"
        )

        print("PostgreSQL:")
        print(version)

        await conn.close()

        print("ASYNCPG CLOSED")

    except Exception as exc:
        print("ASYNCPG ERROR:")
        print(repr(exc))
        raise


asyncio.run(main())
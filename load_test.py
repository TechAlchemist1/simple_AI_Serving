import time
import asyncio
import httpx
# a async function
async def request(client):
    # sends a request to a particulare site
    url = "http://127.0.0.1:5000/serve"
    payload = {"prompt":"Testing the prompt"}
    

    start_time = time.perf_counter()
    response = await client.post(url,json=payload,timeout=60)
    latency = time.perf_counter() - start_time

    return response.status_code, latency

async def main():
    async with httpx.AsyncClient() as client:
        tasks = []
        for _ in range(50):
            task = asyncio.create_task((request(client)))
            tasks.append(task)

        res = []
        for task in tasks:
            singleRes = await task
            res.append(singleRes)

        return res
        
if __name__ == "__main__":
    res = asyncio.run(main())
    user_number = 1
    for status, latency in res:
        print(f"User {user_number:02d} -> Status: {status}, Latency: {latency:.4f}s")
        user_number = user_number + 1



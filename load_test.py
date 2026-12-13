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
        start_time = time.perf_counter()
        for _ in range(50):
            task = asyncio.create_task((request(client)))
            tasks.append(task)

        res = []
        for task in tasks:
            singleRes = await task
            res.append(singleRes)
        total_time = time.perf_counter() - start_time
        print("Total time was: ", total_time)
        return res,total_time
        
if __name__ == "__main__":
    results, total_time = asyncio.run(main())

    for user_number, (status, latency) in enumerate(results, start=1):
        print(f"User {user_number:02d} -> Status: {status}, Latency: {latency:.4f}s")


import uvicorn

if __name__ == "__main__":
    print("[TikTok Shorts Generator Backend] Starting server on http://localhost:8000 ...")
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

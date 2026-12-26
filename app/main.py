from fastapi import FastAPI

app = FastAPI(title="Twiggy Genie")


@app.get("/health")
def health():
    return {"status": "ok"}
   
   
   # Temporary: only for learning, we'll delete it in Step 2
@app.get("/bill")
def bill(price: int, qty: int = 1):
    return {"total": price * qty}
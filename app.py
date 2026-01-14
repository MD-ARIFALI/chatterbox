from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import uvicorn

app = FastAPI()


class ConnectionManager:
    def __init__(self):
        self.rooms: dict[str, list[WebSocket]] = {}
        self.usernames: dict[WebSocket, str] = {}

    async def connect(self, websocket: WebSocket, username: str, room: str):
        self.rooms.setdefault(room, []).append(websocket)
        self.usernames[websocket] = username
        await self.broadcast(room, {
            "type": "system",
            "message": f"{username} joined {room} 👋"
        })

    def disconnect(self, websocket: WebSocket):
        username = self.usernames.get(websocket, "Someone")
        for room, sockets in self.rooms.items():
            if websocket in sockets:
                sockets.remove(websocket)
                return username, room
        return username, None

    async def broadcast(self, room: str, data: dict, sender: WebSocket = None):
        for ws in self.rooms.get(room, []):
            if ws != sender:
                await ws.send_json(data)


manager = ConnectionManager()


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()

    try:
        join_data = await websocket.receive_json()
        username = join_data.get("username", "Anonymous")
        room = join_data.get("room", "general")

        await manager.connect(websocket, username, room)

        while True:
            data = await websocket.receive_json()
            event = data.get("type")

            if event == "chat" and data.get("message").strip():
                await manager.broadcast(
                    room,
                    {
                        "type": "chat",
                        "username": username,
                        "message": data.get("message")
                    },
                    websocket
                )

            elif event == "typing":
                await manager.broadcast(
                    room,
                    {"type": "typing", "username": username},
                    websocket
                )

            elif event == "stop_typing":
                await manager.broadcast(
                    room,
                    {"type": "stop_typing"},
                    websocket
                )

    except WebSocketDisconnect:
        username, room = manager.disconnect(websocket)
        if room:
            await manager.broadcast(room, {
                "type": "system",
                "message": f"{username} left {room} ❌"
            })


if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=8000)

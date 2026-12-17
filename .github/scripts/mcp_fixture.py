import json
import sys


class McpFixture:
    def run(self) -> None:
        for line in sys.stdin:
            message = json.loads(line)
            if "id" not in message:
                continue
            method = message["method"]
            result = self.response(method, message.get("params") or {})
            print(
                json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": result}),
                flush=True,
            )

    def response(self, method: str, params: dict) -> dict:
        if method == "initialize":
            return {
                "protocolVersion": params["protocolVersion"],
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "harness-fixture", "version": "1.0"},
            }
        if method == "tools/list":
            return {
                "tools": [
                    {
                        "name": "read_fixture",
                        "description": "Read a synthetic fixture",
                        "inputSchema": {"type": "object", "properties": {}},
                        "annotations": {"readOnlyHint": True},
                    },
                    {
                        "name": "review_fixture",
                        "description": "Requires approval in the synthetic fixture",
                        "inputSchema": {"type": "object", "properties": {}},
                        "annotations": {"readOnlyHint": False},
                    },
                ]
            }
        if method == "tools/call":
            return {"content": [{"type": "text", "text": "fixture-ok"}]}
        return {}


if __name__ == "__main__":
    McpFixture().run()

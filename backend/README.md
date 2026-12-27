# Local API

## Development

From the `backend` directory:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
uvicorn app.main:app --reload --host 127.0.0.1 --port 8765
```

Health check: http://127.0.0.1:8765/api/health

Run tests:

```powershell
pytest
```

The API binds to localhost only. Do not expose it to the LAN or public internet by default.

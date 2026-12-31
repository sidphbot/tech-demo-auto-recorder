"""Recreate and check local demo evidence. No remote services or real orders."""

import json
import os
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

here = Path(__file__).resolve().parent
proof = here / "proof"
proof.mkdir(exist_ok=True)


def write(name, obj):
    (proof / name).write_text(json.dumps(obj, indent=2) + "\n")


def check_lock():
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        meta = base / "pyproject.toml"
        lock = base / "uv.lock"
        meta.write_text(
            '[project]\nname = "demo"\nversion = "1.0.0"\nrequires-python = ">=3.12"\ndependencies = []\n'
        )
        rows = []

        def run(check, rc):
            args = ["uv", "lock"] + (["--check"] if check else []) + ["--offline"]
            before = (meta.read_bytes(), lock.read_bytes() if lock.exists() else None)
            p = subprocess.run(
                args,
                cwd=d,
                env={
                    "PATH": os.environ["PATH"],
                    "UV_NO_CONFIG": "1",
                    "UV_PYTHON": sys.executable,
                    "UV_PYTHON_DOWNLOADS": "never",
                },
                check=False,  # The stale lockfile must return a nonzero status.
                capture_output=True,
                text=True,
                timeout=30,
            )
            assert p.returncode == rc, p.stderr
            if check:
                assert before == (meta.read_bytes(), lock.read_bytes())
            rows.append(
                {
                    "command": " ".join(args),
                    "result": rc,
                    "project": tomllib.loads(meta.read_text())["project"]["version"],
                    "lock": tomllib.loads(lock.read_text())["package"][0]["version"],
                }
            )

        run(False, 0)
        meta.write_text(meta.read_text().replace("1.0.0", "1.1.0"))
        run(True, 1)
        run(False, 0)
        run(True, 0)
        assert [x["lock"] for x in rows] == ["1.0.0", "1.0.0", "1.1.0", "1.1.0"]
        write(
            "uv.json",
            {
                "version": subprocess.check_output(["uv", "--version"], text=True).strip(),
                "runs": rows,
            },
        )


api = FastAPI()
orders = []


class Order(BaseModel):
    quantity: int = Field(ge=1)


@api.post("/orders", status_code=201)
def submit(body: Order):
    orders.append(body.quantity)
    return {"tickets": body.quantity, "orders": len(orders)}


def capture():
    orders.clear()
    rows = []
    with TestClient(api) as client:
        for value, expected in [(0, 422), (2, 201)]:
            data = {"quantity": value}
            r = client.post("/orders", json=data)
            assert r.status_code == expected
            rows.append(
                {"input": data, "status": r.status_code, "body": r.json(), "saved": len(orders)}
            )
        assert rows[0]["saved"] == 0
        assert rows[0]["body"]["detail"][0]["loc"] == ["body", "quantity"]
        assert orders == [2] and rows[1]["body"] == {"tickets": 2, "orders": 1}
        write("fastapi.json", {"events": rows})


if __name__ == "__main__":
    check_lock()
    capture()
    print("Local uv and FastAPI checks passed.")

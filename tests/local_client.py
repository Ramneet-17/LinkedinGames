"""Use a loopback peer and Host header for in-process API tests."""

from fastapi import FastAPI
from fastapi.testclient import TestClient


def local_client(app: FastAPI, peer: str = "127.0.0.1") -> TestClient:
    return TestClient(app, base_url="http://127.0.0.1", client=(peer, 50000))

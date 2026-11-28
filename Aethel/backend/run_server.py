"""
Aethel Backend Service Launcher
Starts the multi-threaded pure Python standard library HTTP daemon server.
Zero third-party pip dependencies.
"""

import argparse
from config import AETHEL_HOST, AETHEL_PORT
from server import run_server


def main():
    parser = argparse.ArgumentParser(description="Run Project Aethel Multi-Modal AI Backend (Pure Stdlib)")
    parser.add_argument("--host", default=AETHEL_HOST, help=f"Host address (default: {AETHEL_HOST})")
    parser.add_argument("--port", type=int, default=AETHEL_PORT, help=f"Port number (default: {AETHEL_PORT})")
    parser.add_argument("--reload", action="store_true", help="Ignored in pure stdlib mode")

    args = parser.parse_args()

    run_server(host=args.host, port=args.port)


if __name__ == "__main__":
    main()

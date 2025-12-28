"""
Backend startup module with command-line argument support.
Run with: python -m backend --log-file /tmp/run.log
"""
import argparse
import os
import sys

def main():
    parser = argparse.ArgumentParser(description='Google Drive Optimizer Backend Server')
    parser.add_argument(
        '--log-file',
        type=str,
        default='/tmp/run.log',
        help='Path to log file (default: /tmp/run.log)'
    )
    parser.add_argument(
        '--host',
        type=str,
        default='127.0.0.1',
        help='Host to bind to (default: 127.0.0.1)'
    )
    parser.add_argument(
        '--port',
        type=int,
        default=8000,
        help='Port to bind to (default: 8000)'
    )
    parser.add_argument(
        '--reload',
        action='store_true',
        default=True,
        help='Enable auto-reload on code changes (default: True)'
    )
    parser.add_argument(
        '--no-reload',
        action='store_true',
        help='Disable auto-reload'
    )

    args = parser.parse_args()

    # Set log file in environment so main.py can access it
    if args.log_file:
        os.environ['LOG_FILE'] = args.log_file

    # Import uvicorn after setting environment variables
    import uvicorn

    # Determine reload setting
    reload = args.reload and not args.no_reload

    # Run the server
    uvicorn.run(
        "backend.main:app",
        host=args.host,
        port=args.port,
        reload=reload
    )

if __name__ == "__main__":
    main()

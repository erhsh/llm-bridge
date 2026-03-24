"""Command line interface for openai2claude"""
import argparse
import os
import sys


def main():
    """Main entry point for the CLI"""
    parser = argparse.ArgumentParser(
        prog="openai2claude",
        description="Claude to OpenAI API Proxy - Convert Claude API requests to OpenAI compatible API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  openai2claude                                    # Start server on default port 8000
  openai2claude --port 3000                        # Start server on port 3000
  openai2claude --host 127.0.0.1 --port 8080       # Start on specific host and port
  openai2claude --api-key sk-xxx                   # Start with API key
  openai2claude --base-url https://api.deepseek.com  # Use custom OpenAI compatible API

Environment Variables:
  OPENAI_API_KEY      OpenAI API key (required, or use --api-key)
  OPENAI_BASE_URL     OpenAI compatible API base URL (default: https://api.openai.com)
  HOST                Server host (default: 0.0.0.0)
  PORT                Server port (default: 8000)
""",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=os.environ.get("HOST", "0.0.0.0"),
        help="Host to bind the server to (default: 0.0.0.0)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PORT", "8000")),
        help="Port to bind the server to (default: 8000)",
    )
    parser.add_argument(
        "--api-key",
        type=str,
        default=os.environ.get("OPENAI_API_KEY", ""),
        help="OpenAI API key (default: from OPENAI_API_KEY env var)",
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com"),
        help="OpenAI compatible API base URL (default: https://api.openai.com)",
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Enable auto-reload for development",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 0.1.0",
    )

    args = parser.parse_args()

    # Set environment variables from command line args (command line takes priority)
    if args.api_key:
        os.environ["OPENAI_API_KEY"] = args.api_key
    if args.base_url:
        os.environ["OPENAI_BASE_URL"] = args.base_url

    # Check for API key
    if not os.environ.get("OPENAI_API_KEY"):
        print("Warning: OPENAI_API_KEY is not set.", file=sys.stderr)
        print("Set it via --api-key or OPENAI_API_KEY environment variable.", file=sys.stderr)
        print("The server will start but API calls will fail without an API key.", file=sys.stderr)

    # Import and run
    import uvicorn
    from dotenv import load_dotenv

    load_dotenv()

    print(f"Starting Claude to OpenAI Proxy on {args.host}:{args.port}")
    print(f"OpenAI Base URL: {os.environ.get('OPENAI_BASE_URL', 'https://api.openai.com')}")
    print(f"Endpoints:")
    print(f"  - POST http://{args.host}:{args.port}/v1/messages")
    print(f"  - GET  http://{args.host}:{args.port}/v1/models")
    print(f"  - GET  http://{args.host}:{args.port}/health")

    uvicorn.run(
        "openai2claude.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
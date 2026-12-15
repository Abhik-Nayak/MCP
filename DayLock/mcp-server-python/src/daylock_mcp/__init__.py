def main() -> None:
    """Entry point: start the server on stdio."""
    from daylock_mcp.server import mcp

    mcp.run()  # default transport = "stdio"
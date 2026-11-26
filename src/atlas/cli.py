import argparse

from atlas import __version__


def main():
    parser = argparse.ArgumentParser(
        prog="atlas",
        description="Atlas Copilot - Enterprise Support and Knowledge Copilot",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    parser.parse_args()


if __name__ == "__main__":
    main()

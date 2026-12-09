"""Estimate input and output text lengths and token usage offline."""

import argparse

import tiktoken

TEST_INPUT = "Why did the VPN disconnect?"
TEST_OUTPUT = "The VPN disconnected because the connection timed out."


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Estimate tokens for the built-in test input and output."
    )
    parser.add_argument(
        "--query",
        default=TEST_INPUT,
        help="input text to estimate (default: built-in test input)",
    )
    parser.add_argument(
        "--output-text",
        default=TEST_OUTPUT,
        help="output text to estimate (default: built-in test output)",
    )
    parser.add_argument(
        "--model",
        default="gpt-4o-mini",
        help="model used to select the tokenizer (default: gpt-4o-mini)",
    )
    args = parser.parse_args()

    try:
        encoding = tiktoken.encoding_for_model(args.model)
    except KeyError:
        parser.error(f"no tokenizer is known for model {args.model!r}")

    input_tokens = len(encoding.encode(args.query))
    output_tokens = len(encoding.encode(args.output_text))

    print(f"Model tokenizer: {args.model}")
    print(f"Input: {len(args.query):,} characters, {input_tokens:,} tokens")
    print(
        f"Output: {len(args.output_text):,} characters, {output_tokens:,} tokens"
    )
    print(f"Total: {input_tokens + output_tokens:,} tokens")
    print(
        "Offline estimate for the provided text only; API usage can differ "
        "because of prompts, message formatting, and model-side details."
    )


if __name__ == "__main__":
    main()

"""Display recent API token usage recorded by Atlas."""

import sqlite3

from atlas.usage_store import USAGE_DATABASE


def main() -> None:
    if not USAGE_DATABASE.exists():
        print(f"No API usage has been recorded yet ({USAGE_DATABASE}).")
        return

    with sqlite3.connect(USAGE_DATABASE) as connection:
        totals = connection.execute(
            """
            SELECT task_name, COUNT(*), SUM(total_tokens)
            FROM api_token_usage
            GROUP BY task_name
            ORDER BY task_name
            """
        ).fetchall()
        recent = connection.execute(
            """
            SELECT used_at, task_name, model, input_tokens, output_tokens,
                   total_tokens, outcome
            FROM api_token_usage
            ORDER BY id DESC
            LIMIT 20
            """
        ).fetchall()

    print("Totals by task (calls, tokens):")
    for task_name, calls, tokens in totals:
        print(f"  {task_name}: {calls} calls, {tokens or 0} known tokens")

    print("\nMost recent calls:")
    for row in reversed(recent):
        used_at, task, model, input_tokens, output_tokens, total_tokens, outcome = row
        print(
            f"  {used_at} | {task} | {model} | "
            f"in={input_tokens} out={output_tokens} total={total_tokens} | {outcome}"
        )


if __name__ == "__main__":
    main()

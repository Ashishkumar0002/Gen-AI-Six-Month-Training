"""One live model call. Only run after configuring Azure and accepting its cost."""
import sys

from advisor import create_client, default_effort, friendly_error, get_settings, reasoning_options


def main() -> int:
    try:
        settings = get_settings()
    except RuntimeError as exc:
        print(exc)
        return 1
    try:
        client = create_client(settings)
        reply = client.responses.create(
            model=settings["deployment"],
            input="Reply with exactly: Connection OK",
            max_output_tokens=1000,
            store=False,
            **reasoning_options(default_effort()),
        )
        print("Model says:", reply.output_text)
        if reply.usage:
            print("Tokens used:", reply.usage.total_tokens)
        return 0
    except Exception as exc:
        print(friendly_error(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())

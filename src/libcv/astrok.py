"""Optional adapter for the Astrok site loader installed in the calling project."""

import json
import subprocess
from collections.abc import Callable, Iterator
from importlib.resources import files
from pathlib import Path


def documents(
    root: Path, report: Callable[[str], None]
) -> Iterator[tuple[Path, dict[str, object], str]]:
    # Reading the module on stdin makes Node resolve @astrokjs/okf from the
    # caller's npm project, even when libcv was installed in a Python environment.
    script = files("libcv").joinpath("astrok.mjs").read_bytes()
    try:
        result = subprocess.run(
            ["node", "--input-type=module", "-", str(root)],
            input=script,
            capture_output=True,
            timeout=30,
            check=True,
        )
    except FileNotFoundError as exc:
        raise ValueError("Astrok needs Node.js 24 or 26 on PATH") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Astrok timed out reading the bundle") from exc
    except subprocess.CalledProcessError as exc:
        if b"ERR_MODULE_NOT_FOUND" in exc.stderr:
            raise ValueError(
                "Install @astrokjs/okf in the current npm project"
            ) from exc
        raise ValueError(
            f"Astrok could not load {root}. Check the bundle and Node version."
        ) from exc
    payload = json.loads(result.stdout)
    for message in payload["warnings"]:
        report(f"Astrok: {message}")
    for path, metadata, body in payload["documents"]:
        yield Path(path), metadata, "\n".join(body.splitlines())

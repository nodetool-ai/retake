"""Share the pinned sound engine between isolated song and plugin builds."""
import re


def sounds_lock(text):
    """Keep the pinned sounds dependency without the desktop packages."""
    found = []
    for match in re.finditer(r"\bLockedDep\s*\{([^{}]*)\}", text):
        body = match[1]
        if re.search(r'^\s*name\s*:\s*"sounds"\s*,?\s*$', body, re.MULTILINE):
            fields = "\n".join("      " + line.strip() for line in body.splitlines() if line.strip())
            found.append(f"Lock {{\n  deps: [\n    LockedDep {{\n{fields}\n    }}\n  ]\n}}\n")
    if len(found) != 1:
        raise ValueError("Expected one pinned sounds dependency in package.lock")
    return found[0]

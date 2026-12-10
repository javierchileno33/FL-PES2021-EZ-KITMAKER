"""Release notes for a version, from CHANGELOG.md."""
import sys


def main():
    ver = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    out, inside = [], False
    with open("CHANGELOG.md", encoding="utf-8") as fh:
        for line in fh.read().splitlines():
            if line.startswith("## "):
                if inside:
                    break
                inside = line.strip() == f"## {ver}"
                continue
            if inside:
                out.append(line)
    print("\n".join(out).strip() or f"FL / PES 2021 Kit Generator {ver}")


if __name__ == "__main__":
    main()

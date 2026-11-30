"""Read one label per line and emit unique nonempty labels in first-seen order."""
import sys


def normalize(lines):
    seen = set()
    for line in lines:
        label = line.strip()
        if label and label not in seen:
            seen.add(label)
            yield label


def main():
    lines = sys.stdin.buffer.read().decode("utf-8-sig").splitlines()
    output = "".join(label + "\n" for label in normalize(lines))
    sys.stdout.buffer.write(output.encode("utf-8"))


if __name__ == "__main__":
    main()

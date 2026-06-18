import os
import sys

BUILTINS = {"echo", "exit", "type"}

def find_executable(command):
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        full_path = os.path.join(directory, command)

        if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
            return full_path

    return None

while True:
    sys.stdout.write("$ ")
    sys.stdout.flush()

    try:
        line = input()
    except EOFError:
        break

    parts = line.split()

    if not parts:
        continue

    cmd = parts[0]

    if cmd == "exit":
        break

    elif cmd == "echo":
        print(" ".join(parts[1:]))

    elif cmd == "type":
        target = parts[1]

        if target in BUILTINS:
            print(f"{target} is a shell builtin")
        else:
            executable = find_executable(target)

            if executable:
                print(f"{target} is {executable}")
            else:
                print(f"{target}: not found")
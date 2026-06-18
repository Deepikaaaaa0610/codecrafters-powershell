import os
import sys
import subprocess

BUILTINS = {"echo", "exit", "type", "pwd"}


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

    parts = line.strip().split()

    if not parts:
        continue

    command = parts[0]

    if command == "exit":
        break

    elif command == "echo":
        print(" ".join(parts[1:]))

    elif command == "pwd":
        print(os.getcwd())

    elif command == "type":
        if len(parts) < 2:
            continue

        target = parts[1]

        if target in BUILTINS:
            print(f"{target} is a shell builtin")
        else:
            executable = find_executable(target)

            if executable:
                print(f"{target} is {executable}")
            else:
                print(f"{target}: not found")

    else:
        executable = find_executable(command)

        if executable:
            subprocess.run(
                [command] + parts[1:],
                executable=executable
            )
        else:
            print(f"{command}: command not found")
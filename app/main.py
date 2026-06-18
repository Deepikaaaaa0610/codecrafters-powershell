import os
import sys
import subprocess

BUILTINS = {"echo", "exit", "type"}


def find_executable(command):
    path_env = os.environ.get("PATH", "")

    for directory in path_env.split(os.pathsep):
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

    # Builtins
    if command == "exit":
        break

    elif command == "echo":
        print(" ".join(parts[1:]))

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

    # External commands
    else:
        executable = find_executable(command)

        if executable:
            try:
                subprocess.run(
                    [command] + parts[1:],
                    executable=executable
                )
            except Exception:
                print(f"{command}: command not found")
        else:
            print(f"{command}: command not found")
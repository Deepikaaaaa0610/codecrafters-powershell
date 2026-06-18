import os
import sys
import subprocess

BUILTINS = {"echo", "exit", "type", "pwd", "cd"}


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

    # exit
    if command == "exit":
        break

    # echo
    elif command == "echo":
        print(" ".join(parts[1:]))

    # pwd
    elif command == "pwd":
        print(os.getcwd())

    # cd
    elif command == "cd":
        if len(parts) < 2:
            continue

        directory = parts[1]

        try:
            os.chdir(directory)
        except OSError:
            print(f"cd: {directory}: No such file or directory")

    # type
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

    # external commands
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
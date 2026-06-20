import os
import sys
import shlex
import subprocess


BUILTINS = ["echo", "exit", "type", "pwd", "cd"]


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

    line = sys.stdin.readline()

    if not line:
        break

    line = line.rstrip("\n")

    if not line:
        continue

    try:
        tokens = shlex.split(line)
    except ValueError:
        continue

    if not tokens:
        continue

    command = tokens[0]
    args = tokens[1:]

    # exit
    if command == "exit":
        if args and args[0] == "0":
            sys.exit(0)
        continue

    # echo
    elif command == "echo":
        print(" ".join(args))

    # pwd
    elif command == "pwd":
        print(os.getcwd())

    # cd
    elif command == "cd":
        target = args[0] if args else os.path.expanduser("~")

        if target == "~":
            target = os.path.expanduser("~")

        try:
            os.chdir(os.path.expanduser(target))
        except FileNotFoundError:
            print(f"cd: {target}: No such file or directory")

    # type
    elif command == "type":
        if not args:
            continue

        target = args[0]

        if target in BUILTINS:
            print(f"{target} is a shell builtin")
        else:
            executable = find_executable(target)

            if executable:
                print(f"{target} is {executable}")
            else:
                print(f"{target}: not found")

    # external command
    else:
        executable = find_executable(command)

        if executable is None:
            print(f"{command}: command not found")
            continue

        try:
            result = subprocess.run(
                [executable] + args,
                capture_output=True,
                text=True,
            )

            if result.stdout:
                print(result.stdout, end="")

            if result.stderr:
                print(result.stderr, end="", file=sys.stderr)

        except Exception:
            print(f"{command}: command not found")
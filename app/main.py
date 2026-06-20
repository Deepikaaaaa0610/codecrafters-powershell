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
        tokens = shlex.split(line, posix=True)
    except ValueError:
        continue

    if not tokens:
        continue

    stdout_file = None

    if ">" in tokens:
        idx = tokens.index(">")
        if idx + 1 < len(tokens):
            stdout_file = tokens[idx + 1]
            tokens = tokens[:idx]

    elif "1>" in tokens:
        idx = tokens.index("1>")
        if idx + 1 < len(tokens):
            stdout_file = tokens[idx + 1]
            tokens = tokens[:idx]

    if not tokens:
        continue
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
        tokens = shlex.split(line, posix=True)
    except ValueError:
        continue

    if not tokens:
        continue

    stdout_file = None

    if ">" in tokens:
        idx = tokens.index(">")
        if idx + 1 < len(tokens):
            stdout_file = tokens[idx + 1]
            tokens = tokens[:idx]

    elif "1>" in tokens:
        idx = tokens.index("1>")
        if idx + 1 < len(tokens):
            stdout_file = tokens[idx + 1]
            tokens = tokens[:idx]

    if not tokens:
        continue

    command = tokens[0]
    args = tokens[1:]

    if command == "exit":
        if args and args[0] == "0":
            sys.exit(0)
        continue

    elif command == "echo":
        output = " ".join(args)

        if stdout_file:
            with open(stdout_file, "w") as f:
                f.write(output + "\n")
        else:
            print(output)

    elif command == "pwd":
        output = os.getcwd()

        if stdout_file:
            with open(stdout_file, "w") as f:
                f.write(output + "\n")
        else:
            print(output)

    elif command == "cd":
        target = args[0] if args else os.path.expanduser("~")

        if target == "~":
            target = os.path.expanduser("~")

        try:
            os.chdir(os.path.expanduser(target))
        except FileNotFoundError:
            print(f"cd: {target}: No such file or directory")

    elif command == "type":
        if not args:
            continue

        target = args[0]

        if target in BUILTINS:
            output = f"{target} is a shell builtin"
        else:
            executable = find_executable(target)

            if executable:
                output = f"{target} is {executable}"
            else:
                output = f"{target}: not found"

        if stdout_file:
            with open(stdout_file, "w") as f:
                f.write(output + "\n")
        else:
            print(output)

    else:
        executable = find_executable(command)

        if executable is None:
            print(f"{command}: command not found")
            continue

        try:
            if stdout_file:
                with open(stdout_file, "w") as f:
                    subprocess.run(
                        [command] + args,
                        executable=executable,
                        stdout=f,
                        stderr=sys.stderr,
                        text=True,
                    )
            else:
                subprocess.run(
                    [command] + args,
                    executable=executable,
                    text=True,
                )

        except Exception:
            print(f"{command}: command not found")
    command = tokens[0]
    args = tokens[1:]

    if command == "exit":
        if args and args[0] == "0":
            sys.exit(0)
        continue

    elif command == "echo":
        output = " ".join(args)

        if stdout_file:
            with open(stdout_file, "w") as f:
                f.write(output + "\n")
        else:
            print(output)

    elif command == "pwd":
        output = os.getcwd()

        if stdout_file:
            with open(stdout_file, "w") as f:
                f.write(output + "\n")
        else:
            print(output)

    elif command == "cd":
        target = args[0] if args else os.path.expanduser("~")

        if target == "~":
            target = os.path.expanduser("~")

        try:
            os.chdir(os.path.expanduser(target))
        except FileNotFoundError:
            print(f"cd: {target}: No such file or directory")

    elif command == "type":
        if not args:
            continue

        target = args[0]

        if target in BUILTINS:
            output = f"{target} is a shell builtin"
        else:
            executable = find_executable(target)

            if executable:
                output = f"{target} is {executable}"
            else:
                output = f"{target}: not found"

        if stdout_file:
            with open(stdout_file, "w") as f:
                f.write(output + "\n")
        else:
            print(output)

    else:
        executable = find_executable(command)

        if executable is None:
            print(f"{command}: command not found")
            continue

        try:
            if stdout_file:
                with open(stdout_file, "w") as f:
                    subprocess.run(
                        [executable] + args,
                        stdout=f,
                        stderr=sys.stderr,
                        text=True,
                    )
            else:
                subprocess.run(
                    [executable] + args,
                    text=True,
                )

        except Exception:
            print(f"{command}: command not found")
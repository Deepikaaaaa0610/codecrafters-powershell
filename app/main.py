import sys

BUILTINS = {"echo", "exit", "type"}

while True:
    sys.stdout.write("$ ")
    sys.stdout.flush()

    try:
        command = input()
    except EOFError:
        break

    parts = command.split()

    if not parts:
        continue

    cmd = parts[0]

    if cmd == "exit":
        if len(parts) > 1 and parts[1] == "0":
            break

    elif cmd == "echo":
        print(" ".join(parts[1:]))

    elif cmd == "type":
        if len(parts) > 1:
            target = parts[1]

            if target in BUILTINS:
                print(f"{target} is a shell builtin")
            else:
                print(f"{target}: not found")

    else:
        print(f"{cmd}: command not found")
import sys

builtins = {"echo", "exit", "type"}

while True:
    print("$ ", end="", flush=True)

    command_line = input()
    parts = command_line.split()

    if not parts:
        continue

    command = parts[0]
    args = parts[1:]

    if command == "exit":
        if len(args) > 0 and args[0] == "0":
            sys.exit(0)

    elif command == "echo":
        print(" ".join(args))

    elif command == "type":
        target = args[0]

        if target in builtins:
            print(f"{target} is a shell builtin")
        else:
            print(f"{target}: not found")
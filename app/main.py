builtins = ["echo", "exit", "type"]

if command == "type":
    target = args[0]

    if target in builtins:
        print(f"{target} is a shell builtin")
    else:
        print(f"{target}: not found")
builtins = {"echo", "exit", "type"}

...

if command == "exit":
    if args and args[0] == "0":
        sys.exit(0)

elif command == "echo":
    print(" ".join(args))

elif command == "type":
    target = args[0]

    if target in builtins:
        print(f"{target} is a shell builtin")
    else:
        print(f"{target}: not found")

else:
    print(f"{command}: command not found")
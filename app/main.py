import sys

BUILTINS = {"echo", "exit", "type"}

def main():
    while True:
        sys.stdout.write("$ ")
        sys.stdout.flush()

        try:
            command = input().strip()
        except EOFError:
            break

        parts = command.split()

        if len(parts) > 0 and parts[0] == "type":
            if len(parts) > 1:
                target = parts[1]

                if target in BUILTINS:
                    print(f"{target} is a shell builtin")
                else:
                    print(f"{target}: not found")
            continue

        print(f"{command}: command not found")

if __name__ == "__main__":
    main()
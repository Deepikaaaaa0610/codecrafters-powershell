if command == "exit":
    break

elif command == "echo":
    print(" ".join(parts[1:]))

elif command == "pwd":
    print(os.getcwd())

elif command == "cd":
    if len(parts) < 2:
        continue

    directory = parts[1]

    try:
        os.chdir(directory)
    except FileNotFoundError:
        print(f"cd: {directory}: No such file or directory")

elif command == "type":
    ...
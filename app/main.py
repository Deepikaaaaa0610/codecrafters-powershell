import sys
import os
import subprocess
import shlex


def parse_redirection(tokens):
    """
    Scans tokens for output redirection operators (> or 1>).
    Returns (command_tokens, output_file) where output_file is None
    if no redirection was found.
    """
    command_tokens = []
    output_file = None
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token in (">", "1>"):
            # The next token should be the filename
            if i + 1 < len(tokens):
                output_file = tokens[i + 1]
                i += 2
                continue
            else:
                # Malformed redirection, just skip the operator
                i += 1
                continue
        command_tokens.append(token)
        i += 1
    return command_tokens, output_file


def run_command(line):
    tokens = shlex.split(line)
    if not tokens:
        return

    command_tokens, output_file = parse_redirection(tokens)
    if not command_tokens:
        return

    cmd_name = command_tokens[0]
    args = command_tokens[1:]

    # --- Handle builtins ---
    if cmd_name == "exit":
        sys.exit(int(args[0]) if args else 0)

    if cmd_name == "echo":
        output_text = " ".join(args) + "\n"
        if output_file:
            os.makedirs(os.path.dirname(output_file) or ".", exist_ok=True)
            with open(output_file, "w") as f:
                f.write(output_text)
        else:
            sys.stdout.write(output_text)
        return

    if cmd_name == "pwd":
        output_text = os.getcwd() + "\n"
        if output_file:
            os.makedirs(os.path.dirname(output_file) or ".", exist_ok=True)
            with open(output_file, "w") as f:
                f.write(output_text)
        else:
            sys.stdout.write(output_text)
        return

    if cmd_name == "cd":
        target = args[0] if args else os.environ.get("HOME", "/")
        try:
            os.chdir(os.path.expanduser(target))
        except FileNotFoundError:
            sys.stderr.write(f"cd: {target}: No such file or directory\n")
        return

    if cmd_name == "type":
        # Simplified type builtin
        builtins = {"echo", "exit", "type", "pwd", "cd"}
        name = args[0] if args else ""
        if name in builtins:
            sys.stdout.write(f"{name} is a shell builtin\n")
        else:
            path = find_in_path(name)
            if path:
                sys.stdout.write(f"{name} is {path}\n")
            else:
                sys.stdout.write(f"{name}: not found\n")
        return

    # --- Handle external commands ---
    full_path = find_in_path(cmd_name)
    if full_path is None:
        sys.stderr.write(f"{cmd_name}: command not found\n")
        return

    if output_file:
        os.makedirs(os.path.dirname(output_file) or ".", exist_ok=True)
        with open(output_file, "w") as out_f:
            # stdout -> file, stderr stays connected to terminal
            subprocess.run([cmd_name] + args, stdout=out_f, stderr=sys.stderr)
    else:
        subprocess.run([cmd_name] + args)


def find_in_path(cmd_name):
    path_dirs = os.environ.get("PATH", "").split(os.pathsep)
    for directory in path_dirs:
        candidate = os.path.join(directory, cmd_name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def main():
    while True:
        sys.stdout.write("$ ")
        sys.stdout.flush()
        try:
            line = input()
        except EOFError:
            break

        if not line.strip():
            continue

        run_command(line)


if __name__ == "__main__":
    main()
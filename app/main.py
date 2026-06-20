import sys
import os
import subprocess
import shlex


def parse_redirection(tokens):
    """
    Scans tokens for output redirection operators (>, 1>, >>, 1>>, 2>).
    Returns (command_tokens, stdout_file, stdout_append, stderr_file).
    stdout_append is True if the operator was >> or 1>> (append mode),
    False if it was > or 1> (overwrite mode).
    """
    command_tokens = []
    stdout_file = None
    stdout_append = False
    stderr_file = None
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token in (">", "1>"):
            if i + 1 < len(tokens):
                stdout_file = tokens[i + 1]
                stdout_append = False
                i += 2
                continue
            else:
                i += 1
                continue
        elif token in (">>", "1>>"):
            if i + 1 < len(tokens):
                stdout_file = tokens[i + 1]
                stdout_append = True
                i += 2
                continue
            else:
                i += 1
                continue
        elif token == "2>":
            if i + 1 < len(tokens):
                stderr_file = tokens[i + 1]
                i += 2
                continue
            else:
                i += 1
                continue
        command_tokens.append(token)
        i += 1
    return command_tokens, stdout_file, stdout_append, stderr_file


def ensure_parent_dir(filepath):
    parent = os.path.dirname(filepath)
    if parent:
        os.makedirs(parent, exist_ok=True)


def write_builtin_output(text, stdout_file, stdout_append, stderr_file):
    """
    Builtins (echo, pwd) only ever produce stdout (no errors here),
    so we only need to honor stdout_file. If stderr_file was given,
    we still need to create that file (empty), per spec ("files are
    created if they don't exist").
    """
    if stderr_file:
        ensure_parent_dir(stderr_file)
        open(stderr_file, "w").close()

    if stdout_file:
        ensure_parent_dir(stdout_file)
        mode = "a" if stdout_append else "w"
        with open(stdout_file, mode) as f:
            f.write(text)
    else:
        sys.stdout.write(text)


def run_command(line):
    tokens = shlex.split(line)
    if not tokens:
        return

    command_tokens, stdout_file, stdout_append, stderr_file = parse_redirection(tokens)
    if not command_tokens:
        return

    cmd_name = command_tokens[0]
    args = command_tokens[1:]

    # --- Handle builtins ---
    if cmd_name == "exit":
        sys.exit(int(args[0]) if args else 0)

    if cmd_name == "echo":
        output_text = " ".join(args) + "\n"
        write_builtin_output(output_text, stdout_file, stdout_append, stderr_file)
        return

    if cmd_name == "pwd":
        output_text = os.getcwd() + "\n"
        write_builtin_output(output_text, stdout_file, stdout_append, stderr_file)
        return

    if cmd_name == "cd":
        target = args[0] if args else os.environ.get("HOME", "/")
        try:
            os.chdir(os.path.expanduser(target))
        except FileNotFoundError:
            err_text = f"cd: {target}: No such file or directory\n"
            if stderr_file:
                ensure_parent_dir(stderr_file)
                with open(stderr_file, "w") as f:
                    f.write(err_text)
            else:
                sys.stderr.write(err_text)
        return

    if cmd_name == "type":
        builtins = {"echo", "exit", "type", "pwd", "cd"}
        name = args[0] if args else ""
        if name in builtins:
            output_text = f"{name} is a shell builtin\n"
        else:
            path = find_in_path(name)
            if path:
                output_text = f"{name} is {path}\n"
            else:
                output_text = f"{name}: not found\n"
        write_builtin_output(output_text, stdout_file, stdout_append, stderr_file)
        return

    # --- Handle external commands ---
    full_path = find_in_path(cmd_name)
    if full_path is None:
        err_text = f"{cmd_name}: command not found\n"
        if stderr_file:
            ensure_parent_dir(stderr_file)
            with open(stderr_file, "w") as f:
                f.write(err_text)
        else:
            sys.stderr.write(err_text)
        return

    # Prepare stdout target
    if stdout_file:
        ensure_parent_dir(stdout_file)
        mode = "a" if stdout_append else "w"
        stdout_target = open(stdout_file, mode)
    else:
        stdout_target = sys.stdout

    # Prepare stderr target
    if stderr_file:
        ensure_parent_dir(stderr_file)
        stderr_target = open(stderr_file, "w")
    else:
        stderr_target = sys.stderr

    try:
        subprocess.run([cmd_name] + args, stdout=stdout_target, stderr=stderr_target)
    finally:
        if stdout_file:
            stdout_target.close()
        if stderr_file:
            stderr_target.close()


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
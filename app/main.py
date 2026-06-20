import sys
import os
import subprocess
import shlex


# Tracks background jobs: list of dicts with keys: job_num, pid, process, command
background_jobs = []
next_job_num = 1


def parse_redirection(tokens):
    """
    Scans tokens for output redirection operators (>, 1>, >>, 1>>, 2>, 2>>).
    Returns (command_tokens, stdout_file, stdout_append, stderr_file, stderr_append).
    *_append is True if the operator was the doubled form (>>, 1>>, 2>>),
    False if it was the single form (>, 1>, 2>).
    """
    command_tokens = []
    stdout_file = None
    stdout_append = False
    stderr_file = None
    stderr_append = False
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
                stderr_append = False
                i += 2
                continue
            else:
                i += 1
                continue
        elif token == "2>>":
            if i + 1 < len(tokens):
                stderr_file = tokens[i + 1]
                stderr_append = True
                i += 2
                continue
            else:
                i += 1
                continue
        command_tokens.append(token)
        i += 1
    return command_tokens, stdout_file, stdout_append, stderr_file, stderr_append


def parse_background(tokens):
    """
    Checks if the last token is '&'. If so, strips it and returns
    (remaining_tokens, is_background=True). Otherwise returns
    (tokens, is_background=False).
    """
    if tokens and tokens[-1] == "&":
        return tokens[:-1], True
    return tokens, False


def ensure_parent_dir(filepath):
    parent = os.path.dirname(filepath)
    if parent:
        os.makedirs(parent, exist_ok=True)


def write_builtin_output(text, stdout_file, stdout_append, stderr_file, stderr_append):
    if stderr_file:
        ensure_parent_dir(stderr_file)
        if stderr_append:
            if not os.path.exists(stderr_file):
                open(stderr_file, "w").close()
        else:
            open(stderr_file, "w").close()

    if stdout_file:
        ensure_parent_dir(stdout_file)
        mode = "a" if stdout_append else "w"
        with open(stdout_file, mode) as f:
            f.write(text)
    else:
        sys.stdout.write(text)


BUILTIN_NAMES = {"echo", "exit", "type", "pwd", "cd", "jobs"}


def format_jobs_output():
    """
    Builds the text output for the `jobs` builtin, listing all background
    jobs (both Running and Done), in the format:

        [1]   Running                 sleep 10 &
        [2]-  Running                 sleep 20 &
        [3]+  Done                    sleep 1

    Rules:
    - Jobs are displayed in order by job number (ascending).
    - The most recently STARTED job (by job_num) gets '+' among jobs still
      considered for marker purposes; second most recent gets '-'; rest get
      a space. (Marker logic is based on all known jobs being listed here,
      consistent with prior stage.)
    - 'Running' jobs show a trailing ' &' on the command; 'Done' jobs do not.
    - After this call, any 'Done' jobs are removed from background_jobs so
      they won't appear in subsequent `jobs` calls (one-time display, i.e.
      reaping).
    """
    global background_jobs

    # First, determine status for every tracked job without removing yet,
    # so marker assignment (+/-) considers all currently tracked jobs.
    job_statuses = []  # list of (job, status) where status is "Running" or "Done"
    for job in background_jobs:
        if job["process"].poll() is None:
            job_statuses.append((job, "Running"))
        else:
            job_statuses.append((job, "Done"))

    # Determine current (+) and previous (-) markers based on job_num recency
    # across ALL tracked jobs (matching prior stage's marker semantics).
    by_recency = sorted(background_jobs, key=lambda j: j["job_num"], reverse=True)
    current_job_num = by_recency[0]["job_num"] if len(by_recency) >= 1 else None
    previous_job_num = by_recency[1]["job_num"] if len(by_recency) >= 2 else None

    # Display in ascending order by job number.
    by_job_num = sorted(job_statuses, key=lambda pair: pair[0]["job_num"])

    lines = []
    done_job_nums = []
    for job, status in by_job_num:
        if job["job_num"] == current_job_num:
            marker = "+"
        elif job["job_num"] == previous_job_num:
            marker = "-"
        else:
            marker = " "

        status_field = status.ljust(24)
        if status == "Running":
            command_display = job["command"] + " &"
        else:
            command_display = job["command"]
            done_job_nums.append(job["job_num"])

        lines.append(f"[{job['job_num']}]{marker}  {status_field}{command_display}")

    # Reap: remove Done jobs from background_jobs after building this output.
    if done_job_nums:
        background_jobs = [j for j in background_jobs if j["job_num"] not in done_job_nums]

    return "\n".join(lines) + ("\n" if lines else "")


def run_command(line):
    global next_job_num

    tokens = shlex.split(line)
    if not tokens:
        return

    tokens, is_background = parse_background(tokens)
    if not tokens:
        return

    command_tokens, stdout_file, stdout_append, stderr_file, stderr_append = parse_redirection(tokens)
    if not command_tokens:
        return

    cmd_name = command_tokens[0]
    args = command_tokens[1:]

    # --- Handle builtins (builtins run in foreground regardless of & for now) ---
    if cmd_name == "exit":
        sys.exit(int(args[0]) if args else 0)

    if cmd_name == "echo":
        output_text = " ".join(args) + "\n"
        write_builtin_output(output_text, stdout_file, stdout_append, stderr_file, stderr_append)
        return

    if cmd_name == "pwd":
        output_text = os.getcwd() + "\n"
        write_builtin_output(output_text, stdout_file, stdout_append, stderr_file, stderr_append)
        return

    if cmd_name == "cd":
        target = args[0] if args else os.environ.get("HOME", "/")
        try:
            os.chdir(os.path.expanduser(target))
        except FileNotFoundError:
            err_text = f"cd: {target}: No such file or directory\n"
            if stderr_file:
                ensure_parent_dir(stderr_file)
                mode = "a" if stderr_append else "w"
                with open(stderr_file, mode) as f:
                    f.write(err_text)
            else:
                sys.stderr.write(err_text)
        return

    if cmd_name == "jobs":
        output_text = format_jobs_output()
        write_builtin_output(output_text, stdout_file, stdout_append, stderr_file, stderr_append)
        return

    if cmd_name == "type":
        name = args[0] if args else ""
        if name in BUILTIN_NAMES:
            output_text = f"{name} is a shell builtin\n"
        else:
            path = find_in_path(name)
            if path:
                output_text = f"{name} is {path}\n"
            else:
                output_text = f"{name}: not found\n"
        write_builtin_output(output_text, stdout_file, stdout_append, stderr_file, stderr_append)
        return

    # --- Handle external commands ---
    full_path = find_in_path(cmd_name)
    if full_path is None:
        err_text = f"{cmd_name}: command not found\n"
        if stderr_file:
            ensure_parent_dir(stderr_file)
            mode = "a" if stderr_append else "w"
            with open(stderr_file, mode) as f:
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
        mode = "a" if stderr_append else "w"
        stderr_target = open(stderr_file, mode)
    else:
        stderr_target = sys.stderr

    if is_background:
        process = subprocess.Popen(
            [cmd_name] + args,
            stdout=stdout_target,
            stderr=stderr_target,
        )

        job_num = next_job_num
        next_job_num += 1

        background_jobs.append({
            "job_num": job_num,
            "pid": process.pid,
            "process": process,
            "command": " ".join([cmd_name] + args),
        })

        sys.stdout.write(f"[{job_num}] {process.pid}\n")
        sys.stdout.flush()

        return
    else:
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
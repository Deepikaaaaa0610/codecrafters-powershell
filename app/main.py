import sys
import os
import subprocess
import shlex


background_jobs = []
next_job_num = 1


def parse_redirection(tokens):
    """
    Scans tokens for output redirection operators (>, 1>, >>, 1>>, 2>, 2>>).
    Returns (command_tokens, stdout_file, stdout_append, stderr_file, stderr_append).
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


def _compute_markers(job_list):
    """
    Given the full set of currently tracked jobs (Running + Done, before
    any reaping), returns a dict job_num -> marker ('+', '-', or ' ').
    Based on job_num recency: highest = '+', second highest = '-', rest = ' '.
    """
    sorted_by_recency = sorted(job_list, key=lambda j: j["job_num"], reverse=True)
    markers = {}
    for idx, job in enumerate(sorted_by_recency):
        if idx == 0:
            markers[job["job_num"]] = "+"
        elif idx == 1:
            markers[job["job_num"]] = "-"
        else:
            markers[job["job_num"]] = " "
    return markers


def _format_line(job, status, marker):
    status_field = status.ljust(24)
    if status == "Running":
        command_display = job["command"] + " &"
    else:
        command_display = job["command"]
    return f"[{job['job_num']}]{marker}  {status_field}{command_display}"


def reap_finished_jobs():
    """
    Shared reaping logic used both automatically (before each prompt) and
    by the `jobs` builtin.

    Computes markers ONCE across the full current job list (before removing
    anything), so Done and Running jobs are scored consistently against the
    same snapshot. Then builds Done lines, removes those jobs, and returns
    the Done lines.
    """
    global background_jobs

    if not background_jobs:
        return []

    markers = _compute_markers(background_jobs)

    done_jobs = [job for job in background_jobs if job["process"].poll() is not None]
    if not done_jobs:
        return []

    done_jobs_sorted = sorted(done_jobs, key=lambda j: j["job_num"])
    done_lines = [_format_line(job, "Done", markers[job["job_num"]]) for job in done_jobs_sorted]

    done_job_nums = {job["job_num"] for job in done_jobs}
    background_jobs = [j for j in background_jobs if j["job_num"] not in done_job_nums]

    return done_lines


def format_jobs_output():
    """
    Builds the text output for the `jobs` builtin.

    Computes markers ONCE across the full current job list (Running + Done),
    builds lines for ALL jobs (Done and Running) using that single marker
    snapshot, displays them in ascending job_num order, then removes the
    Done ones from background_jobs.
    """
    global background_jobs

    if not background_jobs:
        return ""

    markers = _compute_markers(background_jobs)

    job_statuses = []
    for job in background_jobs:
        status = "Done" if job["process"].poll() is not None else "Running"
        job_statuses.append((job, status))

    job_statuses.sort(key=lambda pair: pair[0]["job_num"])

    lines = []
    done_job_nums = []
    for job, status in job_statuses:
        lines.append(_format_line(job, status, markers[job["job_num"]]))
        if status == "Done":
            done_job_nums.append(job["job_num"])

    if done_job_nums:
        background_jobs = [j for j in background_jobs if j["job_num"] not in done_job_nums]

    return "\n".join(lines) + ("\n" if lines else "")


def print_auto_reaped_jobs():
    """
    Called before each prompt. Reaps finished jobs and prints their
    'Done' lines directly to the terminal.
    """
    done_lines = reap_finished_jobs()
    for line in done_lines:
        sys.stdout.write(line + "\n")
    if done_lines:
        sys.stdout.flush()


def find_in_path(cmd_name):
    path_dirs = os.environ.get("PATH", "").split(os.pathsep)
    for directory in path_dirs:
        candidate = os.path.join(directory, cmd_name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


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

    # --- Builtins ---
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

    # --- External commands ---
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

    if stdout_file:
        ensure_parent_dir(stdout_file)
        mode = "a" if stdout_append else "w"
        stdout_target = open(stdout_file, mode)
    else:
        stdout_target = sys.stdout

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


def main():
    while True:
        print_auto_reaped_jobs()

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
import sys
import os
import subprocess
import shlex


background_jobs = []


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
    if tokens and tokens[-1] == "&":
        return tokens[:-1], True
    return tokens, False


def split_pipeline(tokens):
    """
    Splits a token list on '|' into a list of command-token-lists.
    """
    segments = []
    current = []
    for token in tokens:
        if token == "|":
            segments.append(current)
            current = []
        else:
            current.append(token)
    segments.append(current)
    return segments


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


def get_next_job_num():
    if not background_jobs:
        return 1
    return max(job["job_num"] for job in background_jobs) + 1


def _compute_markers(job_list):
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


def execute_builtin_for_pipeline(cmd_name, args, stdout_file, stdout_append, stderr_file, stderr_append):
    """
    Executes a builtin command's logic, returning the text it would write
    to stdout and to stderr (without doing the actual I/O). Used by the
    in-process fork-based builtin runner in a pipeline so it can write
    that text to the correct fds (pipe or file).

    Returns (stdout_text, stderr_text, should_exit, exit_code).
    """
    if cmd_name == "exit":
        return "", "", True, (int(args[0]) if args else 0)

    if cmd_name == "echo":
        return " ".join(args) + "\n", "", False, 0

    if cmd_name == "pwd":
        return os.getcwd() + "\n", "", False, 0

    if cmd_name == "cd":
        target = args[0] if args else os.environ.get("HOME", "/")
        try:
            os.chdir(os.path.expanduser(target))
            return "", "", False, 0
        except FileNotFoundError:
            return "", f"cd: {target}: No such file or directory\n", False, 0

    if cmd_name == "jobs":
        return format_jobs_output(), "", False, 0

    if cmd_name == "type":
        name = args[0] if args else ""
        if name in BUILTIN_NAMES:
            return f"{name} is a shell builtin\n", "", False, 0
        else:
            path = find_in_path(name)
            if path:
                return f"{name} is {path}\n", "", False, 0
            else:
                return f"{name}: not found\n", "", False, 0

    # Shouldn't reach here for known builtins.
    return "", "", False, 0


def run_pipeline(segments, is_background):
    """
    Runs a pipeline of 2+ commands (external and/or builtin) connected via
    pipes.

    External commands use subprocess.Popen as before.
    Builtin commands are run via os.fork(): the child process redirects its
    stdin/stdout/stderr to the appropriate pipe fds (or inherits the
    shell's, or opens a redirection file), executes the builtin logic
    in-process, writes the output, then calls os._exit() -- this lets a
    builtin participate in a pipeline exactly like an external command
    would, without needing exec() (the builtin logic is pure Python, not
    a separate executable).
    """
    n = len(segments)
    parsed_segments = []
    for seg_tokens in segments:
        cmd_tokens, stdout_file, stdout_append, stderr_file, stderr_append = parse_redirection(seg_tokens)
        if not cmd_tokens:
            sys.stderr.write("syntax error: empty command in pipeline\n")
            return
        parsed_segments.append((cmd_tokens, stdout_file, stdout_append, stderr_file, stderr_append))

    # Validate all EXTERNAL commands exist in PATH before launching anything.
    for cmd_tokens, *_ in parsed_segments:
        cmd_name = cmd_tokens[0]
        if cmd_name not in BUILTIN_NAMES and find_in_path(cmd_name) is None:
            sys.stderr.write(f"{cmd_name}: command not found\n")
            return

    processes = []       # list of dicts: {"kind": "external"/"builtin", "popen": Popen or None, "pid": int}
    prev_read_fd = None  # read-end fd of the previous pipe (int), or None

    for idx, (cmd_tokens, stdout_file, stdout_append, stderr_file, stderr_append) in enumerate(parsed_segments):
        cmd_name = cmd_tokens[0]
        args = cmd_tokens[1:]
        is_last = (idx == n - 1)
        is_builtin = cmd_name in BUILTIN_NAMES

        # Create a new pipe for this segment's stdout if it's not the last segment.
        if not is_last:
            pipe_read_fd, pipe_write_fd = os.pipe()
        else:
            pipe_read_fd, pipe_write_fd = None, None

        if is_builtin:
            pid = os.fork()
            if pid == 0:
                # --- Child process running the builtin ---
                try:
                    # Wire up stdin.
                    if prev_read_fd is not None:
                        os.dup2(prev_read_fd, sys.stdin.fileno())
                        os.close(prev_read_fd)
                    if pipe_read_fd is not None:
                        os.close(pipe_read_fd)  # child doesn't read from its own output pipe

                    # Wire up stdout.
                    if not is_last:
                        os.dup2(pipe_write_fd, sys.stdout.fileno())
                        os.close(pipe_write_fd)
                    elif stdout_file:
                        ensure_parent_dir(stdout_file)
                        mode_flags = os.O_WRONLY | os.O_CREAT | (os.O_APPEND if stdout_append else os.O_TRUNC)
                        fd = os.open(stdout_file, mode_flags, 0o644)
                        os.dup2(fd, sys.stdout.fileno())
                        os.close(fd)
                    # else: inherit shell's stdout (do nothing)

                    # Wire up stderr.
                    if stderr_file:
                        ensure_parent_dir(stderr_file)
                        mode_flags = os.O_WRONLY | os.O_CREAT | (os.O_APPEND if stderr_append else os.O_TRUNC)
                        fd = os.open(stderr_file, mode_flags, 0o644)
                        os.dup2(fd, sys.stderr.fileno())
                        os.close(fd)
                    # else: inherit shell's stderr (do nothing)

                    stdout_text, stderr_text, should_exit, exit_code = execute_builtin_for_pipeline(
                        cmd_name, args, stdout_file, stdout_append, stderr_file, stderr_append
                    )

                    if stdout_text:
                        os.write(sys.stdout.fileno(), stdout_text.encode())
                    if stderr_text:
                        os.write(sys.stderr.fileno(), stderr_text.encode())

                    os._exit(exit_code if should_exit else 0)
                except Exception:
                    os._exit(1)
            else:
                # --- Parent: just record the child pid ---
                processes.append({"kind": "builtin", "popen": None, "pid": pid})
        else:
            # --- External command: use Popen as before ---
            stdin_target = prev_read_fd if prev_read_fd is not None else None

            opened_stdout_file = None
            opened_stderr_file = None

            if not is_last:
                stdout_target = pipe_write_fd
            else:
                if stdout_file:
                    ensure_parent_dir(stdout_file)
                    mode = "a" if stdout_append else "w"
                    opened_stdout_file = open(stdout_file, mode)
                    stdout_target = opened_stdout_file
                else:
                    stdout_target = None

            if stderr_file:
                ensure_parent_dir(stderr_file)
                mode = "a" if stderr_append else "w"
                opened_stderr_file = open(stderr_file, mode)
                stderr_target = opened_stderr_file
            else:
                stderr_target = None

            process = subprocess.Popen(
                [cmd_name] + args,
                stdin=stdin_target,
                stdout=stdout_target,
                stderr=stderr_target,
            )

            if opened_stdout_file is not None:
                opened_stdout_file.close()
            if opened_stderr_file is not None:
                opened_stderr_file.close()
            if pipe_write_fd is not None:
                os.close(pipe_write_fd)

            processes.append({"kind": "external", "popen": process, "pid": process.pid})

        # Common cleanup: close fds the parent no longer needs.
        if prev_read_fd is not None:
            try:
                os.close(prev_read_fd)
            except OSError:
                pass
        if is_builtin and pipe_write_fd is not None:
            os.close(pipe_write_fd)

        prev_read_fd = pipe_read_fd

    if is_background:
        job_num = get_next_job_num()
        last_proc_info = processes[-1]
        command_str = " | ".join(" ".join(seg) for seg in segments)

        # For job tracking we need a Popen-like object with .poll()/.pid.
        # If the last segment was a builtin (fork), wrap it minimally.
        if last_proc_info["kind"] == "external":
            tracked_process = last_proc_info["popen"]
        else:
            tracked_process = _ForkedProcessHandle(last_proc_info["pid"])

        background_jobs.append({
            "job_num": job_num,
            "pid": last_proc_info["pid"],
            "process": tracked_process,
            "command": command_str,
        })

        sys.stdout.write(f"[{job_num}] {last_proc_info['pid']}\n")
        sys.stdout.flush()
        return
    else:
        for proc_info in processes:
            if proc_info["kind"] == "external":
                proc_info["popen"].wait()
            else:
                os.waitpid(proc_info["pid"], 0)


class _ForkedProcessHandle:
    """
    Minimal Popen-like wrapper around a forked child PID, so background
    job tracking (which calls .poll() and reads .pid) works uniformly
    whether the last pipeline segment was external (real Popen) or a
    builtin (raw os.fork() child).
    """
    def __init__(self, pid):
        self.pid = pid
        self._returncode = None

    def poll(self):
        if self._returncode is not None:
            return self._returncode
        try:
            wpid, status = os.waitpid(self.pid, os.WNOHANG)
            if wpid == 0:
                return None  # still running
            self._returncode = os.WEXITSTATUS(status) if os.WIFEXITED(status) else -1
            return self._returncode
        except ChildProcessError:
            # Already reaped elsewhere; treat as finished.
            self._returncode = 0
            return self._returncode


def run_command(line):
    tokens = shlex.split(line)
    if not tokens:
        return

    tokens, is_background = parse_background(tokens)
    if not tokens:
        return

    if "|" in tokens:
        segments = split_pipeline(tokens)
        run_pipeline(segments, is_background)
        return

    command_tokens, stdout_file, stdout_append, stderr_file, stderr_append = parse_redirection(tokens)
    if not command_tokens:
        return

    cmd_name = command_tokens[0]
    args = command_tokens[1:]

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

        job_num = get_next_job_num()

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
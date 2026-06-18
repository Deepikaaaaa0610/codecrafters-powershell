def parse_command(line):
    args = []
    current = ""
    i = 0
    n = len(line)

    while i < n:
        # Skip whitespace between arguments
        if line[i].isspace():
            if current != "":
                args.append(current)
                current = ""

            while i < n and line[i].isspace():
                i += 1
            continue

        # Build one argument
        while i < n and not line[i].isspace():
            if line[i] == "'":
                i += 1
                while i < n and line[i] != "'":
                    current += line[i]
                    i += 1
                i += 1  # skip closing quote

            elif line[i] == '"':
                i += 1
                while i < n and line[i] != '"':
                    if (
                        line[i] == "\\"
                        and i + 1 < n
                        and line[i + 1] in ['\\', '"', '$', '`']
                    ):
                        current += line[i + 1]
                        i += 2
                    else:
                        current += line[i]
                        i += 1

                i += 1  # skip closing quote

            elif line[i] == "\\":
                i += 1
                if i < n:
                    current += line[i]
                    i += 1

            else:
                current += line[i]
                i += 1

        if current != "":
            args.append(current)
            current = ""

    return args
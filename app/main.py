def parse_command(line):
    args = []
    current = []
    i = 0
    state = "normal"

    while i < len(line):
        ch = line[i]

        if state == "normal":
            if ch in " \t":
                if current:
                    args.append("".join(current))
                    current = []

                while i + 1 < len(line) and line[i + 1] in " \t":
                    i += 1

            elif ch == "'":
                state = "single"

            elif ch == '"':
                state = "double"

            elif ch == "\\":
                i += 1
                if i < len(line):
                    current.append(line[i])

            else:
                current.append(ch)

        elif state == "single":
            if ch == "'":
                state = "normal"
            else:
                current.append(ch)

        elif state == "double":
            if ch == '"':
                state = "normal"

            elif ch == "\\":
                if i + 1 < len(line):
                    nxt = line[i + 1]

                    if nxt in ['"', '\\', '$', '`']:
                        current.append(nxt)
                        i += 1
                    else:
                        current.append("\\")
                else:
                    current.append("\\")

            else:
                current.append(ch)

        i += 1

    if current:
        args.append("".join(current))

    return args
s = open("ladder_diagrams.lsp", encoding="utf-8").read()
depth = 0
instr = False
prev = ""
for ch in s:
    if ch == '"' and prev != "\\":
        instr = not instr
    if not instr:
        if ch == "(":
            depth += 1
        if ch == ")":
            depth -= 1
    prev = ch
print("final depth", depth)
print("lines", s.count("\n"))

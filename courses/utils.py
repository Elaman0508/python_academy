from html import escape


def localized(obj, field, lang="ru"):
    value = getattr(obj, f"{field}_{lang}", "") or getattr(obj, f"{field}_ru", "")
    return value or ""


def render_markup(text):
    if not text:
        return ""
    lines = text.strip().splitlines()
    output = []
    paragraph = []

    def flush():
        if paragraph:
            output.append("<p>" + "<br>".join(paragraph) + "</p>")
            paragraph.clear()

    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()
        if line.lstrip().startswith("```"):
            flush()
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            output.append("<pre class=\"code-block\"><code>" + escape("\n".join(code)) + "</code></pre>")
            continue
        if not stripped:
            flush()
        elif stripped.startswith("### "):
            flush()
            output.append("<h3>" + escape(stripped[4:]) + "</h3>")
        elif stripped.startswith("## "):
            flush()
            output.append("<h2>" + escape(stripped[3:]) + "</h2>")
        elif stripped.startswith("- "):
            flush()
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append("<li>" + escape(lines[i].strip()[2:]) + "</li>")
                i += 1
            output.append("<ul>" + "".join(items) + "</ul>")
            continue
        elif stripped.startswith("> "):
            flush()
            output.append("<div class=\"note\">" + escape(stripped[2:]) + "</div>")
        else:
            paragraph.append(escape(stripped))
        i += 1
    flush()
    return "".join(output)


def identity(request):
    if request.user.is_authenticated:
        return {"user": request.user}
    if not request.session.session_key:
        request.session.create()
    return {"session_key": request.session.session_key}

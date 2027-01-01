"""Stand-ins for Flask, Jinja, Waitress and Paho MQTT, so the tests need only Python.

They do only what Homelab Panel uses, after the documentation and source of Flask 3.1.3,
Werkzeug 3.1.9, Jinja 3.1.6, Waitress 3.0.2 and Paho MQTT 2.1.0. Anything else raises an
error. The virtual machine runs the same tests with the real packages.
"""

import ast
import contextlib
import enum
import html
import json
import re
import sys
import types
from collections.abc import MutableMapping
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit


# ---------------------------------------------------------------- Jinja

class Undefined:
    """A missing variable or key: false, empty text, and an error when looked into."""

    def __bool__(self):
        return False

    def __str__(self):
        return ""


class Markup(str):
    """Text that is already safe HTML."""


def to_json(value):
    """Jinja's tojson filter: JSON that is also safe inside HTML and attributes."""
    text = json.dumps(value)
    for character in "<>&'":
        text = text.replace(character, f"\\u{ord(character):04x}")
    return Markup(text)


FILTERS = {
    "safe": Markup,
    "length": len,
    "capitalize": lambda value: str(value).capitalize(),
    "tojson": to_json,
    "default": lambda value, other: other if isinstance(value, Undefined) else value,
}


def look_up(owner, name, item_first):
    """Jinja tries the attribute first for a.b and the item first for a['b']."""
    if isinstance(owner, Undefined):
        raise LookupError(f"undefined value has no {name!r}")

    def item():
        return owner[name]

    def attribute():
        return getattr(owner, str(name))

    for attempt in (item, attribute) if item_first else (attribute, item):
        try:
            return attempt()
        except (AttributeError, KeyError, IndexError, TypeError):
            continue
    return Undefined()


# What the compiled expressions call.
HELPERS = {"_look_up": look_up, "_filter": lambda name, *values: FILTERS[name](*values)}


class Names(dict):
    """Template variables; an unknown name is undefined instead of an error."""

    def __missing__(self, name):
        return HELPERS.get(name, Undefined())


class JinjaToPython(ast.NodeTransformer):
    """Give a Python expression the Jinja meaning of a.b, a['b'] and value|filter."""

    @staticmethod
    def call(name, *arguments):
        return ast.Call(ast.Name(name, ast.Load()), list(arguments), [])

    def visit_Attribute(self, node):
        return self.call("_look_up", self.visit(node.value), ast.Constant(node.attr), ast.Constant(False))

    def visit_Subscript(self, node):
        return self.call("_look_up", self.visit(node.value), self.visit(node.slice), ast.Constant(True))

    def visit_BinOp(self, node):
        if not isinstance(node.op, ast.BitOr):
            return self.generic_visit(node)
        arguments = [self.visit(argument) for argument in getattr(node.right, "args", [])]
        name = node.right.func.id if isinstance(node.right, ast.Call) else node.right.id
        return self.call("_filter", ast.Constant(name), self.visit(node.left), *arguments)


def compile_expression(text):
    """Compile one Jinja expression to a function of the template variables."""
    text = re.sub(r"\bnone\b", "None", re.sub(r"\btrue\b", "True", text.strip()))
    tree = ast.fix_missing_locations(JinjaToPython().visit(ast.parse(text, mode="eval")))
    code = compile(tree, "<template>", "eval")
    return lambda names: eval(code, {"__builtins__": {}}, names)


class Template:
    """Render text with {{ }}, if, for, set and with, and escape every value."""

    def __init__(self, source):
        self.tokens = re.split(r"(\{%.*?%\}|\{\{.*?\}\})", source.removesuffix("\n"), flags=re.S)
        self.position = 0
        self.nodes, end = self.parse()
        if end is not None:
            raise SyntaxError(f"unexpected {end}")

    def parse(self):
        """Read nodes up to the tag that ends this block."""
        nodes = []
        while self.position < len(self.tokens):
            token = self.tokens[self.position]
            self.position += 1
            if token.startswith("{{"):
                nodes.append(self.output(compile_expression(token[2:-2])))
            elif token.startswith("{%"):
                tag = token[2:-2].strip()
                word = tag.split()[0]
                if word in ("elif", "else", "endif", "endfor", "endwith"):
                    return nodes, tag
                nodes.append(getattr(self, "tag_" + word)(tag[len(word):].strip()))
            else:
                nodes.append(lambda names, text=token: text)
        return nodes, None

    @staticmethod
    def run(nodes, names):
        return "".join(node(names) for node in nodes)

    @staticmethod
    def output(expression):
        def render(names):
            value = expression(names)
            if isinstance(value, Markup):
                return str(value)
            return html.escape(str(value)).replace("&#x27;", "&#39;").replace("&quot;", "&#34;")
        return render

    def tag_if(self, text):
        branches, condition, end = [], compile_expression(text), None
        while end != "endif":
            nodes, end = self.parse()
            branches.append((condition, nodes))
            if end.startswith("elif"):
                condition = compile_expression(end[4:])
            elif end == "else":
                condition = lambda names: True
        return lambda names: next((self.run(nodes, names) for test, nodes in branches if test(names)), "")

    def tag_for(self, text):
        targets, _, values = text.partition(" in ")
        targets, values = [name.strip() for name in targets.split(",")], compile_expression(values)
        body, end = self.parse()
        otherwise = []
        if end == "else":
            otherwise, end = self.parse()

        def render(names):
            output = []
            for value in values(names):
                parts = [value] if len(targets) == 1 else value
                output.append(self.run(body, Names(names, **dict(zip(targets, parts, strict=True)))))
            return "".join(output) if output else self.run(otherwise, names)
        return render

    def tag_set(self, text):
        name, _, value = text.partition("=")
        value = compile_expression(value)

        def render(names):
            names[name.strip()] = value(names)
            return ""
        return render

    def tag_with(self, text):
        name, _, value = text.partition("=")
        value = compile_expression(value)
        body, _end = self.parse()
        return lambda names: self.run(body, Names(names, **{name.strip(): value(names)}))


# ---------------------------------------------------------------- Flask

class Response:
    """An answer with the parts the panel sets and the tests read."""

    def __init__(self, body="", status=200, content_type="text/html; charset=utf-8"):
        self.data = body.encode() if isinstance(body, str) else body
        self.status_code = status
        self.headers = {"Content-Type": content_type}
        self.vary = types.SimpleNamespace(add=lambda name: self.headers.__setitem__("Vary", name))

    @property
    def location(self):
        return self.headers.get("Location")

    def get_data(self, as_text=False):
        return self.data.decode() if as_text else self.data

    def get_json(self):
        return json.loads(self.data)


class Values(dict):
    """Query or form values with Werkzeug's get(key, default, type)."""

    def get(self, key, default=None, type=None):
        value = super().get(key, default)
        if type is None or key not in self:
            return value
        try:
            return type(value)
        except ValueError:
            return default


class Current:
    """Flask's request object for the request that is being handled."""

    now = None

    def __getattr__(self, name):
        return getattr(Current.now, name)


class Session(MutableMapping):
    """Flask's session: a dictionary that belongs to the current request's browser."""

    def __getitem__(self, key):
        return Current.now.session[key]

    def __setitem__(self, key, value):
        Current.now.session[key] = value

    def __delitem__(self, key):
        del Current.now.session[key]

    def __iter__(self):
        return iter(Current.now.session)

    def __len__(self):
        return len(Current.now.session)


request = Current()
session = Session()


class Flask:
    """Routes, hooks and templates, called directly by the test client."""

    active = None

    def __init__(self, _name, template_folder, static_folder):
        self.templates, self.static = Path(template_folder), Path(static_folder)
        self.config, self.rules, self.before, self.after, self.compiled = {}, [], [], [], {}
        self.route("/static/<filename>", endpoint="static")(
            lambda filename: Response((self.static / filename).read_bytes(), content_type="text/javascript"))
        Flask.active = self

    def route(self, rule, methods=("GET",), endpoint=None):
        def register(function):
            pattern = re.compile(re.sub(r"<(\w+)>", r"(?P<\1>[^/]+)", rule))
            self.rules.append((rule, pattern, methods, endpoint or function.__name__, function))
            return function
        return register

    def get(self, rule):
        return self.route(rule)

    def post(self, rule):
        return self.route(rule, methods=("POST",))

    def before_request(self, function):
        self.before.append(function)
        return function

    def after_request(self, function):
        self.after.append(function)
        return function

    def run(self, *_args, **_options):
        raise AssertionError("The development server must not be used")

    def test_client(self):
        return Client(self)

    def handle(self, method, path, query, form, headers, browser_session):
        """Find the route and run it with its hooks, as Flask does."""
        found = [(rule, rule[1].fullmatch(path)) for rule in self.rules]
        found = [(rule, match) for rule, match in found if match]
        allowed = [(rule, match) for rule, match in found if method in rule[2]]
        Flask.active = self
        Current.now = types.SimpleNamespace(
            method=method, path=path, args=Values(query), form=Values(form), session=browser_session,
            endpoint=allowed[0][0][3] if allowed else None,
            accept_mimetypes=types.SimpleNamespace(best=headers.get("Accept")))
        try:
            answer = next((answer for hook in self.before if (answer := hook()) is not None), None)
            if answer is None and allowed:
                rule, match = allowed[0]
                answer = rule[4](**match.groupdict())
            elif answer is None:
                answer = ("", 405 if found else 404)
            body, status = answer if isinstance(answer, tuple) else (answer, None)
            response = body if isinstance(body, Response) else Response(body)
            response.status_code = status or response.status_code
            for hook in self.after:
                response = hook(response)
            return response
        finally:
            Current.now = None


class Client:
    """One browser with its own session."""

    def __init__(self, app):
        self.app, self.session = app, {}

    def open(self, method, url, query_string=None, data=None, headers=None):
        parts = urlsplit(url)
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        query.update({key: str(value) for key, value in (query_string or {}).items()})
        return self.app.handle(method, parts.path, query, data or {}, headers or {}, self.session)

    def get(self, url, **options):
        return self.open("GET", url, **options)

    def post(self, url, **options):
        return self.open("POST", url, **options)

    @contextlib.contextmanager
    def session_transaction(self):
        yield self.session


def url_for(endpoint, **values):
    rule = next(rule[0] for rule in Flask.active.rules if rule[3] == endpoint)
    for name in re.findall(r"<(\w+)>", rule):
        rule = rule.replace(f"<{name}>", quote(str(values.pop(name)), safe=""))
    return rule + ("?" + urlencode(values) if values else "")


def redirect(location):
    response = Response(status=302)
    response.headers["Location"] = location
    return response


def jsonify(*values, **names):
    return Response(json.dumps(values[0] if values else names), content_type="application/json")


def flash(message, category="message"):
    session.setdefault("_flashes", []).append((category, message))


def get_flashed_messages(with_categories=False):
    messages = session.pop("_flashes", [])
    return messages if with_categories else [message for _category, message in messages]


def render_template(name, **names):
    app = Flask.active
    if name not in app.compiled:
        app.compiled[name] = Template((app.templates / name).read_text(encoding="utf-8"))
    template = app.compiled[name]
    return template.run(template.nodes, Names(
        names, request=request, session=session, url_for=url_for, get_flashed_messages=get_flashed_messages))


# ---------------------------------------------------------------- Waitress and Paho

def must_be_replaced(*_args, **_options):
    """The tests replace everything that would listen or connect."""
    raise AssertionError("A simulated test tried to use the network")


class CallbackAPIVersion(enum.Enum):
    VERSION1 = 1
    VERSION2 = 2


def install():
    """Make the stand-ins importable under the real names."""
    def module(name, **content):
        created = types.ModuleType(name)
        vars(created).update(content)
        sys.modules[name] = created
        return created

    module("flask", Flask=Flask, render_template=render_template, redirect=redirect, url_for=url_for,
           flash=flash, request=request, session=session, jsonify=jsonify)
    module("waitress", serve=must_be_replaced)
    client = module("paho.mqtt.client", Client=must_be_replaced, CallbackAPIVersion=CallbackAPIVersion,
                    MQTTv311=4, MQTT_ERR_SUCCESS=0, MQTT_ERR_NO_CONN=4,
                    error_string=lambda code: f"error {code}")
    module("paho", mqtt=module("paho.mqtt", client=client))
